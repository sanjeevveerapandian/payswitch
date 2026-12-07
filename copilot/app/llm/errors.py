"""The gateway's errors. Providers turn their own SDK errors into these, so the gateway never needs to know
which provider it is talking to (like wrapping vendor exceptions in your own in Java)."""


class LLMError(Exception):
    """Base class: anything that went wrong getting an answer."""


class ProviderError(LLMError):
    """The provider answered with an error, or could not be reached.

    status_code: the HTTP status (429, 500, 400...), or None for a network failure (no response at all).
    """

    def __init__(self, status_code: int | None, message: str):
        super().__init__(f"{status_code if status_code is not None else 'network'}: {message}")
        self.status_code = status_code
        self.message = message

    @property
    def retryable(self) -> bool:
        """Worth trying again? Only when the problem is temporary and on the provider's side.

        429 (rate limited), 408 (request timeout), 5xx (server fault) and network failures can succeed a
        moment later. Any other 4xx is OUR mistake (bad request, bad key, unknown model, content refused):
        sending the same request again gets the same error, and costs time and quota.
        """
        return self.status_code is None or self.status_code in (408, 429) or self.status_code >= 500


class LLMTimeoutError(LLMError):
    """The call took longer than the configured timeout. Retryable: the next try may be faster."""


class LLMUnavailableError(LLMError):
    """Every attempt on every model failed. The last error is attached as __cause__."""


class BudgetExceededError(LLMError):
    """Today's spend has reached the daily budget. Refused BEFORE calling any provider."""


class StructuredOutputError(LLMError):
    """The model's answer did not match the required JSON schema, even after one repair attempt."""
