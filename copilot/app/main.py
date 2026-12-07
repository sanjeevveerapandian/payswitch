"""The FastAPI application: wiring and startup. The Python counterpart of a Spring Boot main class plus its
@Configuration: Spring builds beans by itself; here create_app() builds them by hand and stores them on
app.state, which keeps every dependency visible (and easy to replace in tests).

Run locally:  uv run uvicorn app.main:app --reload --port 8090
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from psycopg_pool import ConnectionPool

from app.api.routes import router
from app.config import Settings
from app.db.calls import CallRecorder, PgCallRecorder
from app.db.migrate import migrate
from app.llm.errors import BudgetExceededError, LLMUnavailableError, ProviderError, StructuredOutputError
from app.llm.fake import FakeProvider
from app.llm.gateway import LLMGateway
from app.llm.provider import LLMProvider
from app.llm.retry import RetryPolicy

# Log lines at INFO and above, with a timestamp. (Python's default only shows warnings.)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("copilot")


def build_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "fake":
        return FakeProvider(["(fake provider) This answer is scripted; set COPILOT_LLM_PROVIDER=gemini."])
    from app.llm.gemini import GeminiProvider  # imported only when used: tests never load the SDK client
    return GeminiProvider(settings.gemini_api_key, settings.llm_timeout_seconds)


def build_gateway(settings: Settings, provider: LLMProvider, recorder: CallRecorder) -> LLMGateway:
    return LLMGateway(
        provider, recorder,
        model=settings.llm_model, fallback_model=settings.llm_fallback_model, prices=settings.llm_prices,
        timeout_seconds=settings.llm_timeout_seconds, daily_budget_usd=settings.llm_daily_budget_usd,
        retry=RetryPolicy(max_retries=settings.llm_max_retries, base_seconds=settings.llm_backoff_base_seconds,
                          multiplier=settings.llm_backoff_multiplier, jitter=settings.llm_backoff_jitter))


def create_app(settings: Settings | None = None, provider: LLMProvider | None = None,
               recorder: CallRecorder | None = None) -> FastAPI:
    """Tests pass their own provider and recorder; in production everything is built from the settings."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Runs once at startup (before `yield`) and once at shutdown (after it): like @PostConstruct/@PreDestroy.
        cfg = settings or Settings()
        pool = None
        rec = recorder
        if rec is None:
            pool = ConnectionPool(cfg.database_url, min_size=1, max_size=5, open=True)
            with pool.connection() as conn:
                applied = migrate(conn)
            log.info("copilot migrations applied: %s", applied or "none (up to date)")
            rec = PgCallRecorder(pool)
        app.state.settings = cfg
        app.state.recorder = rec
        app.state.gateway = build_gateway(cfg, provider or build_provider(cfg), rec)
        log.info("copilot ready: provider=%s model=%s fallback=%s", cfg.llm_provider, cfg.llm_model,
                 cfg.llm_fallback_model)                   # never the key
        yield
        if pool is not None:
            pool.close()

    app = FastAPI(title="PaySwitch Copilot", version="0.1.0", lifespan=lifespan)
    app.include_router(router)

    # Errors become clear JSON answers instead of a bare 500 (like @RestControllerAdvice).
    @app.exception_handler(BudgetExceededError)
    async def budget(_: Request, e: BudgetExceededError) -> JSONResponse:
        return JSONResponse(status_code=429, content={"error": "budget_exceeded", "detail": str(e)})

    @app.exception_handler(StructuredOutputError)
    async def bad_output(_: Request, e: StructuredOutputError) -> JSONResponse:
        return JSONResponse(status_code=502, content={"error": "invalid_model_output", "detail": str(e)})

    @app.exception_handler(LLMUnavailableError)
    async def unavailable(_: Request, e: LLMUnavailableError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"error": "llm_unavailable", "detail": str(e)})

    @app.exception_handler(ProviderError)
    async def provider_error(_: Request, e: ProviderError) -> JSONResponse:
        # A non-retryable provider error (e.g. 400 bad request, 403 bad key): a gateway fault, not the caller's.
        return JSONResponse(status_code=502, content={"error": "llm_request_rejected", "detail": str(e)})

    return app


app = create_app()
