"""Recording LLM calls, and reading today's spend and stats back.

CallRecorder is the interface; PgCallRecorder writes to Postgres, InMemoryCallRecorder keeps a list (tests).

psycopg here is used SYNCHRONOUSLY, from a thread (asyncio.to_thread), not with its async API: psycopg's
async mode does not run on Windows' default event loop, and these are a few tiny queries per LLM call.
Like calling a blocking JDBC method from a separate thread pool so the event loop (the "request thread")
is never blocked.
"""

import asyncio
import statistics
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Protocol

from psycopg_pool import ConnectionPool


@dataclass(frozen=True)
class CallRecord:
    purpose: str
    provider: str
    model: str
    status: str                      # ok | error | refused | invalid_output
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Decimal = Decimal(0)
    latency_ms: int = 0
    attempts: int = 0
    error: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class CallStats:
    calls: int
    calls_by_status: dict[str, int]
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    avg_latency_ms: float | None     # None when no call reached a provider today
    p95_latency_ms: float | None


class CallRecorder(Protocol):
    async def record(self, call: CallRecord) -> None: ...
    async def spent_today(self) -> Decimal: ...
    async def stats_today(self) -> CallStats: ...


def _short(error: str | None) -> str | None:
    return None if error is None else error[:500]


class InMemoryCallRecorder:
    """For tests: the same behaviour, kept in a list. `now` can be replaced to test the day boundary."""

    def __init__(self, now=lambda: datetime.now(UTC)):
        self.calls: list[CallRecord] = []
        self._now = now

    async def record(self, call: CallRecord) -> None:
        self.calls.append(call)

    def _today(self) -> list[CallRecord]:
        today = self._now().date()
        return [c for c in self.calls if c.created_at.astimezone(UTC).date() == today]

    async def spent_today(self) -> Decimal:
        return sum((c.cost_usd for c in self._today()), Decimal(0))

    async def stats_today(self) -> CallStats:
        today = self._today()
        by_status: dict[str, int] = {}
        for c in today:
            by_status[c.status] = by_status.get(c.status, 0) + 1
        latencies = sorted(c.latency_ms for c in today if c.status != "refused")
        p95 = statistics.quantiles(latencies, n=100, method="inclusive")[94] if len(latencies) > 1 else (
            float(latencies[0]) if latencies else None)
        return CallStats(
            calls=len(today), calls_by_status=by_status,
            input_tokens=sum(c.input_tokens for c in today), output_tokens=sum(c.output_tokens for c in today),
            cost_usd=sum((c.cost_usd for c in today), Decimal(0)),
            avg_latency_ms=statistics.fmean(latencies) if latencies else None, p95_latency_ms=p95)


# "Today" is the UTC day in every query below (and so for the budget):
#   created_at >= date_trunc('day', now(), 'UTC')
# Plain SQL strings with %s parameters only: no value is ever pasted into the SQL text.


class PgCallRecorder:
    def __init__(self, pool: ConnectionPool):
        self._pool = pool

    async def record(self, call: CallRecord) -> None:
        await asyncio.to_thread(self._record, call)

    def _record(self, c: CallRecord) -> None:
        with self._pool.connection() as conn:             # commits when the block ends without an error
            conn.execute(
                """INSERT INTO copilot.llm_calls (created_at, purpose, provider, model, input_tokens, output_tokens,
                                                  cost_usd, latency_ms, attempts, status, error)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (c.created_at, c.purpose[:50], c.provider, c.model[:100], c.input_tokens, c.output_tokens,
                 c.cost_usd, c.latency_ms, c.attempts, c.status, _short(c.error)))

    async def spent_today(self) -> Decimal:
        return await asyncio.to_thread(self._spent_today)

    def _spent_today(self) -> Decimal:
        with self._pool.connection() as conn:
            row = conn.execute("""SELECT COALESCE(SUM(cost_usd), 0) FROM copilot.llm_calls
                                  WHERE created_at >= date_trunc('day', now(), 'UTC')""").fetchone()
            return Decimal(row[0])

    async def stats_today(self) -> CallStats:
        return await asyncio.to_thread(self._stats_today)

    def _stats_today(self) -> CallStats:
        with self._pool.connection() as conn:
            totals = conn.execute("""
                SELECT COUNT(*), COALESCE(SUM(input_tokens), 0), COALESCE(SUM(output_tokens), 0),
                       COALESCE(SUM(cost_usd), 0)
                FROM copilot.llm_calls WHERE created_at >= date_trunc('day', now(), 'UTC')""").fetchone()
            latency = conn.execute("""
                SELECT AVG(latency_ms), percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms)
                FROM copilot.llm_calls
                WHERE created_at >= date_trunc('day', now(), 'UTC') AND status <> 'refused'""").fetchone()
            by_status = dict(conn.execute("""
                SELECT status, COUNT(*) FROM copilot.llm_calls
                WHERE created_at >= date_trunc('day', now(), 'UTC') GROUP BY status""").fetchall())
        return CallStats(
            calls=totals[0], calls_by_status=by_status, input_tokens=totals[1], output_tokens=totals[2],
            cost_usd=Decimal(totals[3]),
            avg_latency_ms=float(latency[0]) if latency[0] is not None else None,
            p95_latency_ms=float(latency[1]) if latency[1] is not None else None)
