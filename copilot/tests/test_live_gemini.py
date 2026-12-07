"""ONE real call to Gemini. Opt-in: skipped unless GEMINI_API_KEY is set (CI and normal runs never pay).

Run it on purpose with:  GEMINI_API_KEY=... uv run pytest -m live
The model and its prices come from the environment (COPILOT_LLM_MODEL, COPILOT_LLM_PRICES), like the app.
"""

import os

import pytest

from app.api.schemas import Classification
from app.config import Settings
from app.db.calls import InMemoryCallRecorder
from app.llm.gemini import GeminiProvider
from app.llm.types import LLMRequest, Message
from app.main import build_gateway

pytestmark = [pytest.mark.live,
              pytest.mark.skipif(not os.environ.get("GEMINI_API_KEY"), reason="GEMINI_API_KEY is not set")]


async def test_a_real_structured_call_to_gemini():
    settings = Settings(llm_provider="gemini")
    recorder = InMemoryCallRecorder()
    gateway = build_gateway(settings, GeminiProvider(settings.gemini_api_key, settings.llm_timeout_seconds), recorder)

    result = await gateway.generate(LLMRequest(
        messages=[Message(role="user", content="<text>Payment TXN42 failed: insufficient funds</text>")],
        temperature=0.0, max_tokens=512, response_schema=Classification), purpose="live-test")

    assert isinstance(result.parsed, Classification)
    assert result.input_tokens > 0 and result.output_tokens > 0 and result.cost_usd > 0
    assert recorder.calls[-1].status == "ok"
