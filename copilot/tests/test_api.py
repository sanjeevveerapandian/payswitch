"""The HTTP API, with the fake provider and the in-memory recorder (no database, no network)."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db.calls import InMemoryCallRecorder
from app.llm.fake import FakeProvider
from app.main import create_app
from tests.conftest import MAIN, PRICES

VALID = '{"category": "reconciliation", "confidence": 0.8, "summary": "Recon found a mismatch."}'


def settings(**overrides) -> Settings:
    values = dict(llm_provider="fake", llm_model=MAIN, llm_fallback_model=None, llm_prices=PRICES,
                  llm_max_retries=0, llm_daily_budget_usd=Decimal("1.00"))
    values.update(overrides)
    return Settings(_env_file=None, **values)


@pytest.fixture
def client_for():
    def build(script, **overrides) -> tuple[TestClient, InMemoryCallRecorder]:
        recorder = InMemoryCallRecorder()
        app = create_app(settings(**overrides), provider=FakeProvider(script), recorder=recorder)
        return TestClient(app), recorder
    return build


def test_health(client_for):
    client, _ = client_for(["x"])
    with client:
        assert client.get("/health").json() == {"status": "ok"}


def test_ask_returns_the_answer_and_its_usage(client_for):
    client, recorder = client_for(["Settlement runs every hour."])
    with client:
        body = client.post("/v1/ask", json={"question": "When does settlement run?"}).json()
    assert body["answer"] == "Settlement runs every hour."
    assert body["usage"]["model"] == MAIN and body["usage"]["attempts"] == 1
    assert recorder.calls[0].purpose == "ask"


def test_classify_returns_a_validated_structure(client_for):
    client, _ = client_for([VALID])
    with client:
        body = client.post("/v1/demo/classify", json={"text": "recon flagged TXN9"}).json()
    assert body["result"] == {"category": "reconciliation", "confidence": 0.8, "summary": "Recon found a mismatch."}


def test_classify_that_never_validates_is_a_502(client_for):
    client, _ = client_for(["nope"])
    with client:
        response = client.post("/v1/demo/classify", json={"text": "x"})
    assert response.status_code == 502
    assert response.json()["error"] == "invalid_model_output"


def test_budget_exceeded_is_a_429(client_for):
    client, _ = client_for(["x"], llm_daily_budget_usd=Decimal("0"))
    with client:
        response = client.post("/v1/ask", json={"question": "hi"})
    assert response.status_code == 429
    assert response.json()["error"] == "budget_exceeded"


def test_stats_add_up_todays_calls(client_for):
    client, _ = client_for(["a", "b"])
    with client:
        client.post("/v1/ask", json={"question": "one"})
        client.post("/v1/ask", json={"question": "two"})
        stats = client.get("/v1/llm/stats").json()
    assert stats["calls"] == 2 and stats["calls_by_status"] == {"ok": 2}
    assert (stats["input_tokens"], stats["output_tokens"]) == (200, 40)
    # 2 x (100 x 0.30 + 20 x 2.50) / 1M = 2 x 0.00008 = 0.00016
    assert Decimal(stats["cost_usd"]) == Decimal("0.00016")
    assert Decimal(stats["budget_remaining_usd"]) == Decimal("1.00") - Decimal("0.00016")


def test_an_empty_question_is_rejected_before_any_llm_call(client_for):
    client, recorder = client_for(["x"])
    with client:
        assert client.post("/v1/ask", json={"question": ""}).status_code == 422
    assert recorder.calls == []


def test_gemini_without_a_key_stops_startup_and_an_empty_key_counts_as_none():
    with pytest.raises(ValueError, match="GEMINI_API_KEY is not set"):
        Settings(_env_file=None, llm_provider="gemini", llm_model=MAIN, llm_prices=PRICES, GEMINI_API_KEY="  ")


def test_the_key_never_shows_up_when_settings_are_printed():
    s = Settings(_env_file=None, llm_provider="gemini", llm_model=MAIN, llm_prices=PRICES,
                 GEMINI_API_KEY="AIza-secret-value")
    assert "AIza-secret-value" not in repr(s) and "AIza-secret-value" not in str(s.model_dump())


def test_a_model_without_a_price_stops_startup():
    with pytest.raises(ValueError, match="no price configured"):
        Settings(_env_file=None, llm_provider="fake", llm_model="unpriced-model", llm_prices={})
