"""The gateway's behaviour with a scripted provider: no network, no real sleeping."""

from decimal import Decimal

import pytest

from app.llm.errors import BudgetExceededError, LLMUnavailableError, ProviderError
from app.llm.fake import FakeProvider
from app.llm.types import LLMRequest, Message
from tests.conftest import FALLBACK, MAIN

REQUEST = LLMRequest(messages=[Message(role="user", content="Why did TXN1 fail?")])


async def test_a_successful_call_records_tokens_cost_and_latency(make_gateway, recorder, fake_time):
    provider = FakeProvider(["Bank A declined it."], input_tokens=1_000, output_tokens=500)

    async def slow_answer(request, model):          # the "provider" takes 250 ms on the fake clock
        fake_time.now += 0.25
        return await FakeProvider.generate(provider, request, model)

    provider.generate = slow_answer
    result = await make_gateway(provider).generate(REQUEST, purpose="ask")

    assert result.text == "Bank A declined it."
    assert (result.model, result.input_tokens, result.output_tokens) == (MAIN, 1_000, 500)
    assert result.cost_usd == Decimal("0.00155")
    assert result.latency_ms == 250
    assert result.attempts == 1
    [call] = recorder.calls
    assert (call.status, call.purpose, call.model, call.provider) == ("ok", "ask", MAIN, "fake")
    assert (call.input_tokens, call.output_tokens, call.cost_usd, call.latency_ms) == (
        1_000, 500, Decimal("0.00155"), 250)


async def test_429_twice_then_success_takes_3_attempts_with_growing_delays(make_gateway, recorder, fake_time):
    provider = FakeProvider([ProviderError(429, "rate limited"), ProviderError(429, "rate limited"), "ok"])

    result = await make_gateway(provider).generate(REQUEST, purpose="ask")

    assert result.text == "ok"
    assert result.attempts == 3
    assert provider.call_count == 3
    assert fake_time.sleeps == [1.0, 2.0]                 # exponential: base 1s, then x2
    assert result.latency_ms == 3000                      # the waits are part of the latency
    assert [c.status for c in recorder.calls] == ["ok"]   # one call, one row, with its 3 attempts
    assert recorder.calls[0].attempts == 3


async def test_a_timeout_is_retried(make_gateway):
    provider = FakeProvider([FakeProvider.TIMEOUT, "late but fine"])

    result = await make_gateway(provider, timeout_seconds=0.05).generate(REQUEST, purpose="ask")

    assert result.text == "late but fine"
    assert result.attempts == 2


async def test_a_400_is_not_retried(make_gateway, recorder, fake_time):
    provider = FakeProvider([ProviderError(400, "invalid argument"), "never reached"])

    with pytest.raises(ProviderError) as e:
        await make_gateway(provider).generate(REQUEST, purpose="ask")

    assert e.value.status_code == 400
    assert provider.call_count == 1
    assert fake_time.sleeps == []
    [call] = recorder.calls
    assert (call.status, call.attempts) == ("error", 1)
    assert "invalid argument" in call.error


async def test_main_model_keeps_failing_so_the_fallback_answers(make_gateway, recorder):
    # 3 attempts on the main model (1 + 2 retries) all fail, then the fallback answers.
    provider = FakeProvider([ProviderError(503, "overloaded")] * 3 + ["from the fallback"])

    result = await make_gateway(provider).generate(REQUEST, purpose="ask")

    assert result.text == "from the fallback"
    assert result.model == FALLBACK
    assert [model for model, _ in provider.calls] == [MAIN, MAIN, MAIN, FALLBACK]
    assert result.attempts == 4
    assert result.cost_usd == Decimal("0.000018")          # priced at the FALLBACK's price: 100 in, 20 out
    [call] = recorder.calls
    assert (call.model, call.status, call.attempts) == (FALLBACK, "ok", 4)


async def test_every_model_failing_is_a_clear_error_and_is_recorded(make_gateway, recorder):
    provider = FakeProvider([ProviderError(500, "boom")])

    with pytest.raises(LLMUnavailableError, match="6 attempts"):
        await make_gateway(provider).generate(REQUEST, purpose="ask")

    [call] = recorder.calls
    assert (call.status, call.attempts) == ("error", 6)


async def test_budget_reached_refuses_before_calling_the_provider(make_gateway, recorder):
    provider = FakeProvider(["expensive answer"], input_tokens=1_000_000, output_tokens=0)
    gateway = make_gateway(provider, daily_budget_usd=Decimal("0.30"))
    await gateway.generate(REQUEST, purpose="ask")             # costs exactly $0.30: the budget is now used up

    with pytest.raises(BudgetExceededError, match="budget"):
        await gateway.generate(REQUEST, purpose="ask")

    assert provider.call_count == 1                            # the second call never reached the provider
    assert [c.status for c in recorder.calls] == ["ok", "refused"]
