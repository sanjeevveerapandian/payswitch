"""Recording every tool call in copilot.tool_calls (or in a list, for tests)."""

import asyncio
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

from psycopg_pool import ConnectionPool


@dataclass(frozen=True)
class ToolCallRecord:
    tool: str
    args: dict[str, Any]
    duration_ms: int
    row_count: int = 0
    error: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class ToolCallRecorder(Protocol):
    async def record(self, call: ToolCallRecord) -> None: ...


class InMemoryToolCallRecorder:
    def __init__(self) -> None:
        self.calls: list[ToolCallRecord] = []

    async def record(self, call: ToolCallRecord) -> None:
        self.calls.append(call)


class PgToolCallRecorder:
    def __init__(self, pool: ConnectionPool):
        self._pool = pool

    async def record(self, call: ToolCallRecord) -> None:
        await asyncio.to_thread(self._record, call)

    def _record(self, c: ToolCallRecord) -> None:
        args = json.dumps(c.args, default=str)[:4000]
        if len(args) == 4000:                         # too big to keep whole: keep it valid JSON instead
            args = json.dumps({"truncated_args": args[:3900]})
        with self._pool.connection() as conn:
            conn.execute("""INSERT INTO copilot.tool_calls (created_at, tool, args, duration_ms, row_count, error)
                            VALUES (%s, %s, %s, %s, %s, %s)""",
                         (c.created_at, c.tool[:64], args, c.duration_ms, c.row_count,
                          c.error[:500] if c.error else None))
