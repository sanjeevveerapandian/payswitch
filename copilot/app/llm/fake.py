"""A provider with scripted answers, for tests and for trying the API without a key. No network, no cost.

Each call takes the next step from the script:
    FakeProvider(["hello", ProviderError(429, "slow down"), FakeProvider.TIMEOUT, '{"a": 1}'])
  - a str        -> answered with that text
  - an exception -> raised (e.g. ProviderError(429, ...) or ProviderError(400, ...))
  - TIMEOUT      -> never answers (the gateway's timeout must cut it off)
When the script runs out, the last step repeats, so FakeProvider(["ok"]) always answers "ok".
"""

import asyncio
from collections.abc import Sequence

from app.llm.types import LLMRequest, ProviderResponse

Step = str | Exception | object


class FakeProvider:
    name = "fake"
    TIMEOUT = object()     # a unique marker value: nothing else can be equal to it

    def __init__(self, script: Sequence[Step] = ("ok",), input_tokens: int = 100, output_tokens: int = 20):
        if not script:
            raise ValueError("the script needs at least one step")
        self._script = list(script)
        self._input_tokens = input_tokens
        self._output_tokens = output_tokens
        self.calls: list[tuple[str, LLMRequest]] = []    # (model, request) of every call, for assertions

    @property
    def call_count(self) -> int:
        return len(self.calls)

    async def generate(self, request: LLMRequest, model: str) -> ProviderResponse:
        step = self._script[min(len(self.calls), len(self._script) - 1)]
        self.calls.append((model, request))
        if step is FakeProvider.TIMEOUT:
            await asyncio.sleep(3600)                    # the gateway's timeout cancels this
        if isinstance(step, Exception):
            raise step
        return ProviderResponse(text=str(step), model=model,
                                input_tokens=self._input_tokens, output_tokens=self._output_tokens)
