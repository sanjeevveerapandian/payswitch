"""Against a REAL Postgres (Testcontainers, like the Java services' tests): migrations and llm_calls."""

from decimal import Decimal

import pytest

from app.db.calls import PgCallRecorder
from app.db.migrate import migrate
from app.llm.errors import ProviderError
from app.llm.fake import FakeProvider
from app.llm.gateway import LLMGateway
from app.llm.retry import RetryPolicy
from app.llm.types import LLMRequest, Message
from tests.conftest import MAIN, PRICES, FakeTime

pytestmark = pytest.mark.postgres

REQUEST = LLMRequest(messages=[Message(role="user", content="hi")])


@pytest.fixture(scope="module")
def pool():
    from psycopg_pool import ConnectionPool
    try:
        from testcontainers.community.postgres import PostgresContainer
        container = PostgresContainer("postgres:16-alpine", driver=None).start()
    except Exception as e:                       # no Docker on this machine: skip, don't fail
        pytest.skip(f"Docker is not available: {e}")
    pool = ConnectionPool(container.get_connection_url(), min_size=1, max_size=3, open=True)
    with pool.connection() as conn:
        migrate(conn)
    yield pool
    pool.close()
    container.stop()


def gateway(provider: FakeProvider, recorder: PgCallRecorder) -> LLMGateway:
    t = FakeTime()
    return LLMGateway(provider, recorder, model=MAIN, fallback_model=None, prices=PRICES, timeout_seconds=5,
                      retry=RetryPolicy(max_retries=0, base_seconds=1.0, multiplier=2.0, jitter=0.0),
                      daily_budget_usd=Decimal("1.00"), sleep=t.sleep, clock=t.clock)


def test_migrations_run_once(pool):
    with pool.connection() as conn:
        assert migrate(conn) == []                 # already applied: nothing runs twice
        versions = [r[0] for r in conn.execute("SELECT version FROM copilot.schema_migrations")]
    assert versions == ["001_llm_calls.sql", "002_tool_calls.sql"]


async def test_every_call_is_recorded_with_tokens_cost_and_latency(pool):
    with pool.connection() as conn:
        conn.execute("TRUNCATE copilot.llm_calls")
    recorder = PgCallRecorder(pool)

    await gateway(FakeProvider(["fine"], input_tokens=1_000, output_tokens=500), recorder).generate(REQUEST, "ask")
    with pytest.raises(ProviderError):
        await gateway(FakeProvider([ProviderError(400, "bad request")]), recorder).generate(REQUEST, "ask")

    with pool.connection() as conn:
        rows = conn.execute("""SELECT purpose, model, input_tokens, output_tokens, cost_usd, attempts, status, error
                               FROM copilot.llm_calls ORDER BY id""").fetchall()
    assert rows[0] == ("ask", MAIN, 1_000, 500, Decimal("0.00155000"), 1, "ok", None)
    assert rows[1][6] == "error" and "bad request" in rows[1][7]       # failures are recorded too

    assert await recorder.spent_today() == Decimal("0.00155")
    stats = await recorder.stats_today()
    assert stats.calls == 2 and stats.calls_by_status == {"ok": 1, "error": 1}
    assert stats.input_tokens == 1_000 and stats.p95_latency_ms is not None
