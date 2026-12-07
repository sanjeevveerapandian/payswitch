"""Request and response bodies of the HTTP API (FastAPI validates and documents them from these models)."""

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class LLMUsage(BaseModel):
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    latency_ms: int
    attempts: int


class AskResponse(BaseModel):
    answer: str
    usage: LLMUsage


class Category(StrEnum):
    """What a piece of operations text is about. A str enum serialises as its value ("payment_failure")."""

    PAYMENT_FAILURE = "payment_failure"
    SYSTEM_HEALTH = "system_health"
    RECONCILIATION = "reconciliation"
    SETTLEMENT = "settlement"
    QUESTION = "question"
    OTHER = "other"


class Classification(BaseModel):
    """The structured answer the model must produce. The gateway validates it against exactly this model."""

    category: Category
    confidence: float = Field(ge=0.0, le=1.0)
    summary: str = Field(min_length=1, max_length=300)


class ClassifyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class ClassifyResponse(BaseModel):
    result: Classification
    usage: LLMUsage


class LLMStats(BaseModel):
    calls: int
    calls_by_status: dict[str, int]
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    avg_latency_ms: float | None
    p95_latency_ms: float | None
    daily_budget_usd: Decimal
    budget_remaining_usd: Decimal
