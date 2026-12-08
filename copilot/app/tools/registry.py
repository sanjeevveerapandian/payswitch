"""Lists the tools and runs them safely: validate input -> run with a timeout -> validate output -> record.

Whatever happens, the caller gets DATA back, never an exception or a stack trace:
    {"error": "invalid input: txn_id: String should match pattern ...", "retryable": false}
The model (Phase 3) can read that and decide what to do; a stack trace would leak internals and help nobody.
"""

import asyncio
import logging
import time
from typing import Any

import httpx
import psycopg
from pydantic import ValidationError

from app.db.tool_calls import ToolCallRecord, ToolCallRecorder
from app.tools.base import Tool, ToolContext

log = logging.getLogger("copilot.tools")


class ToolRegistry:
    def __init__(self, tools: list[Tool], context: ToolContext, recorder: ToolCallRecorder,
                 timeout_seconds: float = 5.0):
        self._tools = {t.name: t for t in tools}
        if len(self._tools) != len(tools):
            raise ValueError("two tools have the same name")
        self._context = context
        self._recorder = recorder
        self._timeout = timeout_seconds

    def specs(self) -> list[dict[str, Any]]:
        return [t.spec() for t in self._tools.values()]

    def names(self) -> list[str]:
        return list(self._tools)

    async def invoke(self, name: str, args: dict[str, Any] | None) -> dict[str, Any]:
        start = time.perf_counter()
        args = args or {}
        result, row_count, error = await self._run(name, args)
        await self._recorder.record(ToolCallRecord(
            tool=name, args=args, duration_ms=round((time.perf_counter() - start) * 1000),
            row_count=row_count, error=error))
        return result

    async def _run(self, name: str, args: dict[str, Any]) -> tuple[dict[str, Any], int, str | None]:
        tool = self._tools.get(name)
        if tool is None:
            return _error(f"unknown tool {name!r}; known tools: {', '.join(self._tools)}", retryable=False)
        try:
            parsed = tool.input_model.model_validate(args)          # 1. before ANY query runs
        except ValidationError as e:
            return _error(f"invalid input: {_describe(e)}", retryable=False)
        try:
            output = await asyncio.wait_for(tool.handler(self._context, parsed), self._timeout)   # 2.
            checked = tool.output_model.model_validate(output)       # 3. the result has the promised shape
        except TimeoutError:
            return _error(f"the tool took longer than {self._timeout}s", retryable=True)
        except psycopg.errors.QueryCanceled:
            return _error("the database query took too long and was cancelled (2 s limit)", retryable=True)
        except psycopg.OperationalError:
            return _error("a PaySwitch database is not reachable right now", retryable=True)
        except httpx.HTTPError:
            return _error("the PaySwitch switch API is not reachable right now", retryable=True)
        except ValidationError:
            log.exception("tool %s returned output that does not match %s", name, tool.output_model.__name__)
            return _error("internal error: the tool's result had an unexpected shape", retryable=False)
        except Exception:
            log.exception("tool %s failed", name)                    # details in OUR logs, not in the answer
            return _error("internal error in the tool", retryable=False)
        return checked.model_dump(mode="json"), checked.row_count, None


def _error(message: str, *, retryable: bool) -> tuple[dict[str, Any], int, str]:
    return {"error": message, "retryable": retryable}, 0, message


def _describe(e: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, err['loc'])) or '(input)'}: {err['msg']}" for err in e.errors()[:5])
