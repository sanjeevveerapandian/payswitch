"""The Gemini provider, using Google's official Gen AI SDK (google-genai).

This is the ONLY file that imports the SDK (a project rule): everything else talks to the gateway.
It makes exactly one call: the SDK's own retries are switched off, because the gateway decides when to
retry, and two retry layers on top of each other would multiply the attempts (and the cost).
"""

import httpx
from google import genai
from google.genai import errors, types
from pydantic import SecretStr

from app.llm.errors import ProviderError
from app.llm.types import LLMRequest, ProviderResponse


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: SecretStr, timeout_seconds: float):
        self._client = genai.Client(
            api_key=api_key.get_secret_value(),           # the only place the real key is read
            http_options=types.HttpOptions(
                timeout=int(timeout_seconds * 1000),      # milliseconds; a backstop for the gateway's timeout
                retry_options=types.HttpRetryOptions(attempts=1),   # 1 = no SDK retries
            ),
        )

    async def generate(self, request: LLMRequest, model: str) -> ProviderResponse:
        # Gemini takes the system prompt separately, and calls the assistant role "model".
        system = "\n\n".join(m.content for m in request.messages if m.role == "system") or None
        contents = [
            types.Content(role="model" if m.role == "assistant" else "user", parts=[types.Part(text=m.content)])
            for m in request.messages if m.role != "system"
        ]
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=request.temperature,
            max_output_tokens=request.max_tokens,
        )
        if request.response_schema is not None:
            # Ask Gemini for JSON shaped like the Pydantic model. The gateway still validates the answer:
            # the provider's promise is not proof.
            config.response_mime_type = "application/json"
            config.response_json_schema = request.response_schema.model_json_schema()
        try:
            response = await self._client.aio.models.generate_content(model=model, contents=contents, config=config)
        except errors.APIError as e:
            raise ProviderError(e.code, e.message or e.status or "Gemini API error") from None
        except httpx.TransportError as e:                 # no response at all: DNS, refused, reset, timeout
            raise ProviderError(None, type(e).__name__) from None

        usage = response.usage_metadata
        input_tokens = (usage.prompt_token_count or 0) if usage else 0
        # "Thinking" models bill their internal reasoning tokens as output tokens, so they count for the cost.
        output_tokens = ((usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)) if usage else 0
        return ProviderResponse(text=response.text or "", model=model,
                                input_tokens=input_tokens, output_tokens=output_tokens)
