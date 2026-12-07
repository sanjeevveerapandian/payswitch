"""The LLM gateway: the one door every LLM call goes through (a project rule).

For each call it:
  1. refuses if today's spend has reached the daily budget (before any provider is called);
  2. calls the main model with a timeout, retrying ONLY temporary failures (429, 408, 5xx, timeout, network)
     with exponential backoff + jitter;
  3. if the main model still fails, tries the fallback model the same way;
  4. works out the cost from the token counts and the configured prices;
  5. records the call in copilot.llm_calls, whatever happened (ok, error, refused, invalid_output);
  6. for structured output: validates the JSON against the Pydantic model and, once, sends the validation
     error back to the model to repair it.

async/await: `async def` makes a coroutine, like a method returning a CompletableFuture. `await` waits for
it WITHOUT blocking the thread, so one worker thread can serve many requests while each waits on the network.
"""

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from decimal import Decimal

from pydantic import BaseModel, ValidationError

from app.config import ModelPrice
from app.db.calls import CallRecord, CallRecorder
from app.llm.errors import (
    BudgetExceededError,
    LLMTimeoutError,
    LLMUnavailableError,
    ProviderError,
    StructuredOutputError,
)
from app.llm.pricing import cost_usd
from app.llm.provider import LLMProvider
from app.llm.retry import RetryPolicy
from app.llm.types import LLMRequest, LLMResult, Message, ProviderResponse

JSON_INSTRUCTION = "Reply with only a JSON object that matches this JSON schema, and nothing else:\n{schema}"
REPAIR_INSTRUCTION = ("Your previous reply was not valid for the schema. Errors:\n{errors}\n"
                      "Reply again with only the corrected JSON object.")


class _InvalidOutput(Exception):
    def __init__(self, result: LLMResult, errors: str):
        super().__init__(errors)
        self.result = result
        self.errors = errors


class LLMGateway:
    def __init__(
        self,
        provider: LLMProvider,
        recorder: CallRecorder,
        *,
        model: str,
        fallback_model: str | None,
        prices: dict[str, ModelPrice],
        timeout_seconds: float,
        retry: RetryPolicy,
        daily_budget_usd: Decimal,
        # Injected so tests never really sleep and can check every wait (like the Java RetryPolicy's Sleeper).
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        random_0_to_1: Callable[[], float] = random.random,
        clock: Callable[[], float] = time.perf_counter,
    ):
        self._provider = provider
        self._recorder = recorder
        self._models = [model] + ([fallback_model] if fallback_model and fallback_model != model else [])
        self._prices = prices
        self._timeout = timeout_seconds
        self._retry = retry
        self._budget = daily_budget_usd
        self._sleep = sleep
        self._random = random_0_to_1
        self._clock = clock

    async def generate(self, request: LLMRequest, purpose: str) -> LLMResult:
        """One answer. With request.response_schema set, result.parsed holds the validated object."""
        if request.response_schema is None:
            return await self._call(request, purpose)
        return await self._generate_structured(request, request.response_schema, purpose)

    # ------------------------------------------------------------------------------------------------
    async def _generate_structured(self, request: LLMRequest, schema: type[BaseModel], purpose: str) -> LLMResult:
        instruction = Message(role="system", content=JSON_INSTRUCTION.format(schema=schema.model_json_schema()))
        first = request.model_copy(update={"messages": [instruction, *request.messages]})
        try:
            return await self._call(first, purpose, validate=schema)
        except _InvalidOutput as bad:
            # ONE repair: show the model its own answer and exactly what was wrong with it.
            repair = first.model_copy(update={"messages": [
                *first.messages,
                Message(role="assistant", content=bad.result.text),
                Message(role="user", content=REPAIR_INSTRUCTION.format(errors=bad.errors)),
            ]})
            try:
                return await self._call(repair, f"{purpose}:repair", validate=schema)
            except _InvalidOutput as still_bad:
                raise StructuredOutputError(
                    f"the model's answer did not match {schema.__name__} after one repair attempt: "
                    f"{still_bad.errors}") from None

    async def _call(self, request: LLMRequest, purpose: str, validate: type[BaseModel] | None = None) -> LLMResult:
        spent = await self._recorder.spent_today()
        if spent >= self._budget:
            await self._recorder.record(CallRecord(purpose=purpose, provider=self._provider.name,
                                                   model=self._models[0], status="refused",
                                                   error=f"daily budget reached: spent {spent} of {self._budget}"))
            raise BudgetExceededError(f"daily LLM budget of ${self._budget} reached (spent ${spent} today)")

        start = self._clock()
        attempts = 0
        last_error: Exception | None = None
        for model in self._models:
            for retry_number in range(self._retry.max_retries + 1):       # 0 = the first attempt
                if retry_number > 0:
                    await self._sleep(self._retry.delay_before_retry(retry_number, self._random()))
                attempts += 1
                try:
                    answer = await asyncio.wait_for(self._provider.generate(request, model), self._timeout)
                except TimeoutError:
                    last_error = LLMTimeoutError(f"{model} did not answer within {self._timeout}s")
                    continue
                except ProviderError as e:
                    last_error = e
                    if not e.retryable:
                        await self._record_failure(purpose, model, start, attempts, "error", str(e))
                        raise
                    continue
                except Exception as e:                      # a bug, not a provider error: record it, don't retry
                    await self._record_failure(purpose, model, start, attempts, "error",
                                               f"{type(e).__name__}: {e}")
                    raise
                return await self._finish(purpose, answer, start, attempts, validate)
            # this model is exhausted: fall through to the next one (the fallback), if any
        await self._record_failure(purpose, self._models[-1], start, attempts, "error", str(last_error))
        raise LLMUnavailableError(
            f"no answer after {attempts} attempts on {', '.join(self._models)}: {last_error}") from last_error

    async def _finish(self, purpose: str, answer: ProviderResponse, start: float, attempts: int,
                      validate: type[BaseModel] | None) -> LLMResult:
        result = LLMResult(
            text=answer.text, model=answer.model,
            input_tokens=answer.input_tokens, output_tokens=answer.output_tokens,
            cost_usd=cost_usd(self._prices[answer.model], answer.input_tokens, answer.output_tokens),
            latency_ms=self._elapsed_ms(start), attempts=attempts)
        status, error = "ok", None
        if validate is not None:
            try:
                result.parsed = validate.model_validate_json(result.text)
            except ValidationError as e:
                status, error = "invalid_output", _describe(e)
        await self._recorder.record(CallRecord(
            purpose=purpose, provider=self._provider.name, model=result.model, status=status,
            input_tokens=result.input_tokens, output_tokens=result.output_tokens, cost_usd=result.cost_usd,
            latency_ms=result.latency_ms, attempts=attempts, error=error))
        if error is not None:
            raise _InvalidOutput(result, error)
        return result

    async def _record_failure(self, purpose: str, model: str, start: float, attempts: int, status: str,
                              error: str) -> None:
        await self._recorder.record(CallRecord(purpose=purpose, provider=self._provider.name, model=model,
                                               status=status, latency_ms=self._elapsed_ms(start),
                                               attempts=attempts, error=error))

    def _elapsed_ms(self, start: float) -> int:
        return max(0, round((self._clock() - start) * 1000))


def _describe(e: ValidationError) -> str:
    """A short, model-readable list of what was wrong: 'confidence: Input should be less than or equal to 1'."""
    return "; ".join(f"{'.'.join(map(str, err['loc'])) or '(root)'}: {err['msg']}" for err in e.errors()[:10])
