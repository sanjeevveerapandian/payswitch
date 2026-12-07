"""The data that goes into and comes out of the LLM gateway.

Pydantic models are like Java records with validation built in: the fields are declared with types, and
creating one checks every value (Field(ge=0) means "must be >= 0") and raises a ValidationError if a value
is wrong. Like a record's compact constructor, but generated from the type hints.
"""

from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Message(BaseModel):
    """One message in the conversation. "system" sets the rules; "assistant" is an earlier model reply."""

    role: Literal["system", "user", "assistant"]
    content: str


class LLMRequest(BaseModel):
    # response_schema holds a CLASS (e.g. Classification), which is not a normal data value.
    model_config = ConfigDict(arbitrary_types_allowed=True)

    messages: list[Message] = Field(min_length=1)
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_tokens: int = Field(default=1024, gt=0)
    # If set, the model must answer with JSON matching this Pydantic model, and the gateway checks it.
    response_schema: type[BaseModel] | None = None


class ProviderResponse(BaseModel):
    """What a provider returns for ONE call: the text and the tokens it used. No prices, no retries."""

    text: str
    model: str
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class LLMResult(BaseModel):
    """What the gateway returns: the answer plus everything we measured about getting it."""

    text: str
    parsed: Any | None = None          # the validated object, when a response_schema was given
    model: str                         # the model that actually answered (the fallback, if it was used)
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    latency_ms: int
    attempts: int                      # calls made to providers, including the failed ones
