"""The registry's rules, with fake tools and a fake database (no Docker): validation before any query,
timeouts, errors as data, output checks, caps on untrusted text, and recording every call."""

import asyncio

import psycopg
import pytest
from pydantic import BaseModel

from app.db.tool_calls import InMemoryToolCallRecorder
from app.tools.base import MAX_TEXT, NoInput, Tool, ToolContext, ToolOutput, UntrustedText
from app.tools.payswitch import payswitch_tools
from app.tools.registry import ToolRegistry


class CountingDb:
    """Stands in for ReadOnlyDatabases: counts queries, or raises the error it was given."""

    def __init__(self, error: Exception | None = None):
        self.queries = 0
        self.error = error

    async def query(self, db, sql, params=()):
        self.queries += 1
        if self.error:
            raise self.error
        return []


def registry(db=None, tools=None, timeout=5.0):
    recorder = InMemoryToolCallRecorder()
    reg = ToolRegistry(tools if tools is not None else payswitch_tools(),
                       ToolContext(db=db or CountingDb(), switch_api=None), recorder, timeout_seconds=timeout)
    return reg, recorder


@pytest.mark.parametrize("bad_id", ["", "TXN 1", "TXN1;DROP TABLE transactions", "x" * 65, "TXN'1", "ТХН1"])
async def test_a_bad_txn_id_is_rejected_before_any_sql_runs(bad_id):
    db = CountingDb()
    reg, recorder = registry(db)

    result = await reg.invoke("get_transaction", {"txn_id": bad_id})

    assert result["retryable"] is False and result["error"].startswith("invalid input: txn_id")
    assert db.queries == 0
    assert recorder.calls[0].error.startswith("invalid input")


async def test_unexpected_arguments_are_rejected():
    reg, _ = registry()
    result = await reg.invoke("get_transaction", {"txn_id": "TXN1", "sql": "DELETE FROM transactions"})
    assert "Extra inputs are not permitted" in result["error"]


async def test_an_unknown_tool_is_an_error_result_not_an_exception():
    reg, _ = registry()
    result = await reg.invoke("run_sql", {"query": "SELECT 1"})
    assert result == {"error": result["error"], "retryable": False} and "unknown tool 'run_sql'" in result["error"]


async def test_a_cancelled_query_is_a_retryable_error_result():
    reg, _ = registry(CountingDb(error=psycopg.errors.QueryCanceled("canceling statement due to statement timeout")))
    result = await reg.invoke("get_transaction", {"txn_id": "TXN1"})
    assert result["retryable"] is True and "2 s limit" in result["error"]


async def test_an_unreachable_database_is_a_retryable_error_result():
    reg, _ = registry(CountingDb(error=psycopg.OperationalError("connection refused")))
    result = await reg.invoke("get_transaction", {"txn_id": "TXN1"})
    assert result["retryable"] is True and "not reachable" in result["error"]


async def test_a_bug_never_leaks_a_stack_trace():
    reg, recorder = registry(CountingDb(error=KeyError("secret internal detail")))
    result = await reg.invoke("get_transaction", {"txn_id": "TXN1"})
    assert result == {"error": "internal error in the tool", "retryable": False}
    assert "secret internal detail" not in str(result)


class SlowOut(ToolOutput):
    pass


async def _slow(ctx, args):
    await asyncio.sleep(10)


async def test_a_slow_tool_is_cut_off_by_the_timeout():
    slow = Tool("slow", "never finishes", NoInput, SlowOut, _slow)
    reg, recorder = registry(tools=[slow], timeout=0.05)
    result = await reg.invoke("slow", {})
    assert result["retryable"] is True and "longer than 0.05s" in result["error"]
    assert recorder.calls[0].error is not None


class StrictOut(ToolOutput):
    must_be_int: int


async def _wrong_shape(ctx, args):
    return {"source": ["x"], "must_be_int": "not a number"}


async def test_output_with_the_wrong_shape_is_an_error_result():
    tool = Tool("wrong", "returns bad data", NoInput, StrictOut, _wrong_shape)
    reg, _ = registry(tools=[tool])
    result = await reg.invoke("wrong", {})
    assert result == {"error": "internal error: the tool's result had an unexpected shape", "retryable": False}


async def test_long_untrusted_text_is_cut_and_marked():
    text = "A" * (MAX_TEXT + 50)
    wrapped = UntrustedText.of(text)
    assert len(wrapped.untrusted_text) == MAX_TEXT and wrapped.truncated is True
    assert UntrustedText.of("short").truncated is False and UntrustedText.of(None) is None


async def test_every_invocation_is_recorded_with_its_args_and_row_count():
    class Out(ToolOutput):
        n: int

    class In(BaseModel):
        n: int

    async def handler(ctx, args):
        return Out(source=["test"], row_count=args.n, n=args.n)

    reg, recorder = registry(tools=[Tool("count", "counts", In, Out, handler)])
    await reg.invoke("count", {"n": 3})
    await reg.invoke("count", {"n": "x"})

    assert [(c.tool, c.args, c.row_count, c.error is None) for c in recorder.calls] == [
        ("count", {"n": 3}, 3, True), ("count", {"n": "x"}, 0, False)]


def test_every_tool_has_a_real_description_and_a_strict_schema():
    for tool in payswitch_tools():
        spec = tool.spec()
        assert len(spec["description"]) > 120, f"{tool.name}: a description is a prompt; say what, when, limits"
        assert spec["input_schema"].get("additionalProperties") is False, f"{tool.name} must forbid extra args"
