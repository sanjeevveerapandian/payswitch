"""The interface every LLM provider implements.

typing.Protocol is Python's structural interface: a class "implements" it just by having the same methods,
without writing `implements LLMProvider` (Java's interfaces are nominal; this is like Go's interfaces).
The type checker still verifies that GeminiProvider and FakeProvider have the right method.
"""

from typing import Protocol

from app.llm.types import LLMRequest, ProviderResponse


class LLMProvider(Protocol):
    name: str

    async def generate(self, request: LLMRequest, model: str) -> ProviderResponse:
        """Make ONE call to `model`. No retries, no fallback, no pricing: the gateway does all of that.

        Raises ProviderError for an error answer or a network failure.
        """
        ...
