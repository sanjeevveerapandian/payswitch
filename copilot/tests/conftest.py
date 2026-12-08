"""Shared test helpers. pytest fixtures are like JUnit's @BeforeEach objects: a test asks for one by naming it
as a parameter, and pytest builds it fresh for that test."""

from decimal import Decimal

import pytest

from app.config import ModelPrice
from app.db.calls import InMemoryCallRecorder
from app.llm.fake import FakeProvider
from app.llm.gateway import LLMGateway
from app.llm.retry import RetryPolicy

MAIN = "main-model"
FALLBACK = "fallback-model"
PRICES = {
    MAIN: ModelPrice(input_per_million=Decimal("0.30"), output_per_million=Decimal("2.50")),
    FALLBACK: ModelPrice(input_per_million=Decimal("0.10"), output_per_million=Decimal("0.40")),
}


class FakeTime:
    """A clock that only moves when the gateway "sleeps": no real waiting, and every wait is recorded."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture(scope="session")
def payswitch_db():
    """ONE real PaySwitch Postgres for all tool tests (see tests/payswitch_db.py). Skipped without Docker."""
    from tests import payswitch_db as pdb
    try:
        from testcontainers.community.postgres import PostgresContainer
        container = (PostgresContainer("postgres:16-alpine", driver=None)
                     .with_volume_mapping(str(pdb.SETUP_DIR), "/setup", "ro")
                     .start())
    except Exception as e:
        pytest.skip(f"Docker is not available: {e}")
    try:
        yield pdb.build(container)
    finally:
        container.stop()


@pytest.fixture
def fake_time() -> FakeTime:
    return FakeTime()


@pytest.fixture
def recorder() -> InMemoryCallRecorder:
    return InMemoryCallRecorder()


@pytest.fixture
def make_gateway(fake_time: FakeTime, recorder: InMemoryCallRecorder):
    """make_gateway(provider, **overrides) -> an LLMGateway wired to the fake clock and the in-memory recorder."""

    def build(provider: FakeProvider, **overrides) -> LLMGateway:
        options = dict(
            model=MAIN, fallback_model=FALLBACK, prices=PRICES, timeout_seconds=5.0,
            retry=RetryPolicy(max_retries=2, base_seconds=1.0, multiplier=2.0, jitter=0.2),
            daily_budget_usd=Decimal("1.00"),
            sleep=fake_time.sleep, clock=fake_time.clock,
            random_0_to_1=lambda: 0.5,            # 0.5 = no jitter: the planned delays exactly
        )
        options.update(overrides)
        return LLMGateway(provider, recorder, **options)

    return build
