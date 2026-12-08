"""Settings, read from environment variables (and a local .env file when there is one).

pydantic-settings is the Python version of Spring's @ConfigurationProperties: one typed class, each field
bound from an environment variable, checked when the app starts. A wrong type or a missing value stops the
app at startup instead of failing later in the middle of a request.
"""

from decimal import Decimal
from typing import Literal

from pydantic import AliasChoices, BaseModel, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelPrice(BaseModel):
    """What one model costs, in US dollars per 1 million tokens. Copied from the provider's price page."""

    input_per_million: Decimal = Field(ge=0)
    output_per_million: Decimal = Field(ge=0)


class Settings(BaseSettings):
    # Every field is read from COPILOT_<FIELD NAME>, e.g. llm_model <- COPILOT_LLM_MODEL.
    model_config = SettingsConfigDict(env_prefix="COPILOT_", env_file=".env", extra="ignore")

    # ---- LLM ----
    llm_provider: Literal["gemini", "fake"] = "gemini"
    llm_model: str
    llm_fallback_model: str | None = None
    llm_timeout_seconds: float = Field(default=30.0, gt=0)
    # Retries AFTER the first attempt, per model: 2 means up to 3 attempts on the main model.
    llm_max_retries: int = Field(default=2, ge=0, le=10)
    llm_backoff_base_seconds: float = Field(default=1.0, ge=0)
    llm_backoff_multiplier: float = Field(default=2.0, ge=1)
    llm_backoff_jitter: float = Field(default=0.2, ge=0, lt=1)
    llm_daily_budget_usd: Decimal = Field(default=Decimal("1.00"), ge=0)
    # Prices per model, as JSON in COPILOT_LLM_PRICES. Never hardcoded: providers change them.
    llm_prices: dict[str, ModelPrice] = Field(default_factory=dict)

    # The provider's key. Read from GEMINI_API_KEY (no COPILOT_ prefix: it is the name Google's docs use).
    # SecretStr prints as '**********', so it can never end up in a log line or an error message by accident.
    gemini_api_key: SecretStr | None = Field(default=None, validation_alias=AliasChoices("GEMINI_API_KEY"))

    # ---- Database ----
    # The existing PaySwitch Postgres; the copilot owns only the schema "copilot" in database "payswitch".
    database_url: str = "postgresql://payswitch:payswitch@localhost:5433/payswitch"

    # ---- Read-only access to PaySwitch (the tools) ----
    # The tools read the switch and bank databases as copilot_ro, a role that can only SELECT a few tables
    # (docker/postgres/copilot-readonly.sql). Without its password the tools are simply not available.
    readonly_db_host: str = "localhost"
    readonly_db_port: int = 5433
    readonly_db_user: str = "copilot_ro"
    readonly_db_password: SecretStr | None = Field(default=None, validation_alias=AliasChoices("COPILOT_RO_PASSWORD"))
    # The switch's HTTP API, for the money summary (so the copilot needs no access to customer balances).
    switch_api_url: str = "http://localhost:8083"
    tool_timeout_seconds: float = Field(default=5.0, gt=0)
    # true = GET /v1/tools and POST /v1/tools/{name}/invoke exist (run a tool by hand, without the LLM).
    debug: bool = False

    @field_validator("gemini_api_key", "readonly_db_password", mode="before")
    @classmethod
    def empty_key_means_no_key(cls, value: object) -> object:
        """docker compose passes GEMINI_API_KEY="" when it is not set; treat that as "no key"."""
        return None if isinstance(value, str) and not value.strip() else value

    @model_validator(mode="after")
    def every_model_has_a_price(self) -> "Settings":
        """Fail at startup if a model we may call has no price: otherwise its cost (and the budget) is unknown."""
        for model in filter(None, [self.llm_model, self.llm_fallback_model]):
            if model not in self.llm_prices:
                raise ValueError(f"no price configured for model {model!r}: add it to COPILOT_LLM_PRICES")
        if self.llm_provider == "gemini" and self.gemini_api_key is None:
            raise ValueError("COPILOT_LLM_PROVIDER is gemini but GEMINI_API_KEY is not set")
        return self
