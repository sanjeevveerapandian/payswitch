"""Structured output: the answer must be JSON matching a Pydantic model, with ONE repair attempt."""

import pytest

from app.api.schemas import Category, Classification
from app.llm.errors import StructuredOutputError
from app.llm.fake import FakeProvider
from app.llm.types import LLMRequest, Message

REQUEST = LLMRequest(messages=[Message(role="user", content="<text>TXN1 stuck in CREDIT_SENT</text>")],
                     response_schema=Classification)
VALID = '{"category": "payment_failure", "confidence": 0.9, "summary": "A payment is stuck waiting for the credit."}'


async def test_valid_json_is_parsed(make_gateway):
    result = await make_gateway(FakeProvider([VALID])).generate(REQUEST, purpose="classify")

    assert isinstance(result.parsed, Classification)
    assert result.parsed.category is Category.PAYMENT_FAILURE


async def test_invalid_json_then_valid_succeeds_after_one_repair(make_gateway, recorder):
    provider = FakeProvider(["Sure! Here it is: {category: payment", VALID])

    result = await make_gateway(provider).generate(REQUEST, purpose="classify")

    assert result.parsed.confidence == 0.9
    assert provider.call_count == 2
    # The repair request shows the model its bad answer and the validation error.
    repair_messages = provider.calls[1][1].messages
    assert repair_messages[-2].role == "assistant" and "Sure! Here it is" in repair_messages[-2].content
    assert repair_messages[-1].role == "user" and "Errors" in repair_messages[-1].content
    assert [(c.purpose, c.status) for c in recorder.calls] == [("classify", "invalid_output"),
                                                               ("classify:repair", "ok")]


async def test_json_that_breaks_the_rules_is_repaired_too(make_gateway):
    # Valid JSON, but confidence 1.7 breaks Field(le=1.0): validation, not just parsing, decides.
    provider = FakeProvider(['{"category": "other", "confidence": 1.7, "summary": "x"}', VALID])

    result = await make_gateway(provider).generate(REQUEST, purpose="classify")

    assert "confidence" in provider.calls[1][1].messages[-1].content
    assert result.parsed.confidence == 0.9


async def test_invalid_twice_is_a_clear_error(make_gateway, recorder):
    provider = FakeProvider(["not json", "still not json"])

    with pytest.raises(StructuredOutputError, match="Classification after one repair attempt"):
        await make_gateway(provider).generate(REQUEST, purpose="classify")

    assert provider.call_count == 2                            # exactly one repair, never a loop
    assert [c.status for c in recorder.calls] == ["invalid_output", "invalid_output"]
