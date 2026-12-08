"""The read-only tools over PaySwitch.

Rules every tool here follows:
  - SELECT only, as copilot_ro, with CONSTANT SQL strings; every value is a bound parameter (%s).
  - The input is validated first (a bad txn_id never reaches the database).
  - The result names its source tables and the ids it used, so an answer can cite them.
  - The number of rows is capped (fetch cap + 1 to know whether there was more), long text is cut, and the
    result says so (truncated: true).
  - Text that users or banks wrote (VPAs, reason strings, messages) is wrapped as UntrustedText.
  - An unknown txnId is a normal answer: {"found": false}, not an error.
"""

import json
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.db.readonly import BANK_DATABASES
from app.tools.base import (
    TXN_ID_PATTERN,
    NoInput,
    Tool,
    ToolContext,
    ToolOutput,
    UntrustedText,
    iso,
    rupees,
)

TxnState = Literal["INITIATED", "DEBIT_SENT", "DEBITED", "CREDIT_SENT", "SUCCESS", "FAILED",
                   "REVERSAL_SENT", "REVERSED", "DEEMED_APPROVED"]
BankCode = Literal["BANKA", "BANKB", "BANKC"]
# Decline codes a bank can give (common/DeclineReason.java). A code outside this list is treated as untrusted text.
KNOWN_DECLINE_REASONS = {"INSUFFICIENT_FUNDS", "UNKNOWN_VPA", "ORIGINAL_NOT_FOUND", "ORIGINAL_NOT_SUCCESSFUL",
                         "ALREADY_REVERSED", "SIMULATED_DECLINE", "FENCED"}
MAX_EVENTS = 50
MAX_BANK_ENTRIES = 20       # per bank
MAX_RECON_ITEMS = 20


class TxnIdInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    txn_id: str = Field(pattern=TXN_ID_PATTERN,
                        description="The payment's id, e.g. TXN3F2A9C0E5B7D4A1F8E6C2B9D0A7F4E31")


# ---- get_transaction ----------------------------------------------------------------------------------
class Party(BaseModel):
    vpa: UntrustedText
    bank: str | None


class TransactionOut(ToolOutput):
    txn_id: str | None = None
    state: str | None = None
    amount_paise: int | None = None
    amount_rupees: str | None = None
    payer: Party | None = None
    payee: Party | None = None
    created_at: str | None = None
    updated_at: str | None = None


async def get_transaction(ctx: ToolContext, args: TxnIdInput) -> TransactionOut:
    rows = await ctx.db.query("switch", """
        SELECT txn_id, state, amount, payer_vpa, payee_vpa, payer_bank, payee_bank, created_at, updated_at
        FROM transactions WHERE txn_id = %s""", (args.txn_id,))
    if not rows:
        return TransactionOut(found=False, source=["switch.transactions"], ids=[args.txn_id],
                              note="No payment with this txn_id exists in the switch.")
    r = rows[0]
    return TransactionOut(
        source=["switch.transactions"], ids=[args.txn_id], row_count=1,
        txn_id=r["txn_id"], state=r["state"], amount_paise=r["amount"], amount_rupees=rupees(r["amount"]),
        payer=Party(vpa=UntrustedText.of(r["payer_vpa"]), bank=r["payer_bank"]),
        payee=Party(vpa=UntrustedText.of(r["payee_vpa"]), bank=r["payee_bank"]),
        created_at=iso(r["created_at"]), updated_at=iso(r["updated_at"]))


# ---- get_txn_events -----------------------------------------------------------------------------------
class EventOut(BaseModel):
    from_state: str | None
    to_state: str
    reason: UntrustedText
    at: str


class EventsOut(ToolOutput):
    events: list[EventOut] = Field(default_factory=list)


async def get_txn_events(ctx: ToolContext, args: TxnIdInput) -> EventsOut:
    rows = await ctx.db.query("switch", """
        SELECT from_state, to_state, reason, created_at FROM txn_events
        WHERE txn_id = %s ORDER BY id LIMIT %s""", (args.txn_id, MAX_EVENTS + 1))
    if not rows:
        return EventsOut(found=False, source=["switch.txn_events"], ids=[args.txn_id],
                         note="No history for this txn_id in the switch.")
    shown = rows[:MAX_EVENTS]
    return EventsOut(
        source=["switch.txn_events"], ids=[args.txn_id], row_count=len(shown),
        truncated=len(rows) > MAX_EVENTS,
        note=f"Only the first {MAX_EVENTS} events are shown." if len(rows) > MAX_EVENTS else None,
        events=[EventOut(from_state=r["from_state"], to_state=r["to_state"], reason=UntrustedText.of(r["reason"]),
                         at=iso(r["created_at"])) for r in shown])


# ---- get_bank_entries ---------------------------------------------------------------------------------
class BankEntryOut(BaseModel):
    bank: str
    op: str                          # DEBIT, CREDIT or REVERSE
    status: str                      # SUCCESS, DECLINED, NO_DEBIT or PENDING (still being processed)
    kind: str                        # done | declined | fenced_tombstone | blocked_by_reversal | no_debit | in_progress
    decline_reason: str | None       # a known code, e.g. INSUFFICIENT_FUNDS
    amount_moved_paise: int
    amount_moved_rupees: str
    message: UntrustedText | None
    unrecognised_reason: UntrustedText | None = None
    at: str


class BankEntriesOut(ToolOutput):
    entries: list[BankEntryOut] = Field(default_factory=list)
    banks_checked: list[str] = Field(default_factory=list)


BANK_ENTRIES_SQL = """
    SELECT p.op_type, p.status, p.response, p.created_at,
           COALESCE((SELECT SUM(l.amount)
                     FROM journal_entries j JOIN entry_lines l ON l.journal_entry_id = j.id
                     WHERE j.txn_id = p.txn_id AND j.op_type = p.op_type AND l.amount > 0), 0) AS moved
    FROM processed_requests p
    WHERE p.txn_id = %s
    ORDER BY p.id
    LIMIT %s"""


def _kind(op: str, status: str, reason: str | None) -> str:
    if status == "PENDING":
        return "in_progress"
    if status == "SUCCESS":
        return "done"
    if status == "NO_DEBIT":
        return "no_debit"            # a reverse found no debit; the bank now blocks that debit forever
    if reason == "FENCED":
        return "fenced_tombstone"    # a status check promised this operation will never run
    if reason == "ALREADY_REVERSED" and op == "DEBIT":
        return "blocked_by_reversal" # the reverse came first; a late debit is refused
    return "declined"


async def get_bank_entries(ctx: ToolContext, args: TxnIdInput) -> BankEntriesOut:
    entries: list[BankEntryOut] = []
    truncated = False
    sources: list[str] = []
    for code, db in BANK_DATABASES.items():
        rows = await ctx.db.query(db, BANK_ENTRIES_SQL, (args.txn_id, MAX_BANK_ENTRIES + 1))
        sources += [f"{db}.processed_requests", f"{db}.journal_entries"]
        truncated |= len(rows) > MAX_BANK_ENTRIES
        for r in rows[:MAX_BANK_ENTRIES]:
            saved = json.loads(r["response"]) if r["response"] else {}
            reason = saved.get("reason")
            known = reason if reason in KNOWN_DECLINE_REASONS else None
            entries.append(BankEntryOut(
                bank=code, op=r["op_type"], status=r["status"], kind=_kind(r["op_type"], r["status"], known),
                decline_reason=known, amount_moved_paise=int(r["moved"]), amount_moved_rupees=rupees(int(r["moved"])),
                message=UntrustedText.of(saved.get("message")),
                unrecognised_reason=UntrustedText.of(reason) if reason and not known else None,
                at=iso(r["created_at"])))
    return BankEntriesOut(
        found=bool(entries), source=sources, ids=[args.txn_id], row_count=len(entries), truncated=truncated,
        note=None if entries else "No bank has any operation for this txn_id.",
        entries=entries, banks_checked=list(BANK_DATABASES))


# ---- get_recon_status ---------------------------------------------------------------------------------
class ReconItemOut(BaseModel):
    run_id: int
    window_from: str
    window_to: str
    run_status: str
    category: str
    switch_state: str | None
    action_taken: str
    bank_view: UntrustedText
    resolved_at: str | None


class ReconOut(ToolOutput):
    items: list[ReconItemOut] = Field(default_factory=list)


async def get_recon_status(ctx: ToolContext, args: TxnIdInput) -> ReconOut:
    rows = await ctx.db.query("switch", """
        SELECT i.run_id, r.window_from, r.window_to, r.status AS run_status, i.category, i.switch_state,
               i.action_taken, i.bank_view, i.resolved_at
        FROM recon_items i JOIN recon_runs r ON r.id = i.run_id
        WHERE i.txn_id = %s ORDER BY i.id LIMIT %s""", (args.txn_id, MAX_RECON_ITEMS + 1))
    if not rows:
        return ReconOut(found=False, source=["switch.recon_items", "switch.recon_runs"], ids=[args.txn_id],
                        note="Not reconciled yet (or unknown txn_id). Recon only looks at payments at least "
                             "a few minutes old.")
    shown = rows[:MAX_RECON_ITEMS]
    return ReconOut(
        source=["switch.recon_items", "switch.recon_runs"], ids=[args.txn_id], row_count=len(shown),
        truncated=len(rows) > MAX_RECON_ITEMS,
        items=[ReconItemOut(run_id=r["run_id"], window_from=iso(r["window_from"]), window_to=iso(r["window_to"]),
                            run_status=r["run_status"], category=r["category"], switch_state=r["switch_state"],
                            action_taken=r["action_taken"], bank_view=UntrustedText.of(r["bank_view"]),
                            resolved_at=iso(r["resolved_at"])) for r in shown])


# ---- search_transactions ------------------------------------------------------------------------------
class SearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    state: TxnState | None = None
    bank: BankCode | None = Field(default=None, description="Matches the payer's OR the payee's bank")
    from_: datetime | None = Field(default=None, alias="from", description="Created at or after (ISO-8601)")
    to: datetime | None = Field(default=None, description="Created before (ISO-8601)")
    limit: int = Field(default=20, ge=1, le=50)

    @model_validator(mode="after")
    def from_before_to(self) -> "SearchInput":
        if self.from_ and self.to and self.from_ >= self.to:
            raise ValueError("'from' must be before 'to'")
        return self


class TxnSummaryOut(BaseModel):
    txn_id: str
    state: str
    amount_paise: int
    amount_rupees: str
    payer_bank: str | None
    payee_bank: str | None
    created_at: str


class SearchOut(ToolOutput):
    transactions: list[TxnSummaryOut] = Field(default_factory=list)


# One constant query: each filter is switched off by passing NULL. No SQL is ever built from the input.
SEARCH_SQL = """
    SELECT txn_id, state, amount, payer_bank, payee_bank, created_at FROM transactions
    WHERE (%(state)s::text IS NULL OR state = %(state)s)
      AND (%(bank)s::text IS NULL OR payer_bank = %(bank)s OR payee_bank = %(bank)s)
      AND (%(from)s::timestamptz IS NULL OR created_at >= %(from)s)
      AND (%(to)s::timestamptz IS NULL OR created_at < %(to)s)
    ORDER BY created_at DESC, txn_id DESC
    LIMIT %(limit)s"""


async def search_transactions(ctx: ToolContext, args: SearchInput) -> SearchOut:
    rows = await ctx.db.query("switch", SEARCH_SQL, {
        "state": args.state, "bank": args.bank, "from": args.from_, "to": args.to, "limit": args.limit + 1})
    shown = rows[:args.limit]
    return SearchOut(
        found=bool(shown), source=["switch.transactions"], ids=[r["txn_id"] for r in shown], row_count=len(shown),
        truncated=len(rows) > args.limit,
        note=(f"More payments match; only the newest {args.limit} are shown." if len(rows) > args.limit
              else None if shown else "No payment matches these filters."),
        transactions=[TxnSummaryOut(txn_id=r["txn_id"], state=r["state"], amount_paise=r["amount"],
                                    amount_rupees=rupees(r["amount"]), payer_bank=r["payer_bank"],
                                    payee_bank=r["payee_bank"], created_at=iso(r["created_at"])) for r in shown])


# ---- get_money_summary --------------------------------------------------------------------------------
class BankMoneyOut(BaseModel):
    bank: str
    customer_money_paise: int
    customer_money_rupees: str
    in_transit_paise: int
    in_transit_rupees: str


class MoneySummaryOut(ToolOutput):
    total_paise: int
    total_rupees: str
    customer_money_paise: int
    in_transit_paise: int
    banks: list[BankMoneyOut]
    payments_by_state: dict[str, int]


async def get_money_summary(ctx: ToolContext, _: NoInput) -> MoneySummaryOut:
    response = await ctx.switch_api.get("/admin/money-summary")
    response.raise_for_status()
    s = response.json()
    banks = [BankMoneyOut(bank=b["bank"], customer_money_paise=b["customerMoney"],
                          customer_money_rupees=rupees(b["customerMoney"]), in_transit_paise=b["inTransit"],
                          in_transit_rupees=rupees(b["inTransit"])) for b in s["banks"]]
    return MoneySummaryOut(
        source=["switch-api:/admin/money-summary"], row_count=len(banks),
        total_paise=s["total"], total_rupees=rupees(s["total"]), customer_money_paise=s["customerMoney"],
        in_transit_paise=s["inTransit"], banks=banks, payments_by_state=s.get("txnsByState", {}))


# ---- the tools as the model sees them -----------------------------------------------------------------
def payswitch_tools() -> list[Tool]:
    return [
        Tool("get_transaction",
             "Look up ONE payment by its txn_id. Returns its current state (e.g. SUCCESS, FAILED, REVERSED, "
             "DEEMED_APPROVED), the amount in paise and rupees, the payer and payee VPA and bank, and when it was "
             "created and last updated. Use it first whenever a question names a txn_id. Returns found=false "
             "for an unknown txn_id. Does not include the history: use get_txn_events for that.",
             TxnIdInput, TransactionOut, get_transaction),
        Tool("get_txn_events",
             "The full state history of ONE payment, oldest first: each step (from_state -> to_state), the reason "
             "the switch recorded (e.g. DEBIT_DECLINED:INSUFFICIENT_FUNDS, CREDIT_UNKNOWN: timeout) and the time. "
             "Use it to explain WHY a payment ended where it did. At most 50 events.",
             TxnIdInput, EventsOut, get_txn_events),
        Tool("get_bank_entries",
             "What every bank (Bank A, B and C) did for ONE payment: each DEBIT, CREDIT or REVERSE with its "
             "status, how much money it actually moved, and special cases: fenced_tombstone (a status check "
             "promised the operation will never run), no_debit (a reversal found no debit) and "
             "blocked_by_reversal. Use it to check whether money really moved, e.g. for a DEEMED_APPROVED or "
             "REVERSED payment. At most 20 entries per bank.",
             TxnIdInput, BankEntriesOut, get_bank_entries),
        Tool("get_recon_status",
             "Reconciliation results for ONE payment across recon runs: the category (MATCHED, SWITCH_ONLY, "
             "BANK_ONLY, AMOUNT_MISMATCH, RESOLVED_DEEMED, DEEMED_UNRESOLVED, UNFINISHED), the action taken and "
             "what the banks reported. Returns found=false if the payment has not been reconciled yet (recon "
             "skips payments younger than a few minutes).",
             TxnIdInput, ReconOut, get_recon_status),
        Tool("search_transactions",
             "Find recent payments, newest first, filtered by state, bank (payer's or payee's), and a created-at "
             "time range [from, to). Returns at most `limit` payments (max 50) with id, state, amount and banks; "
             "truncated=true means more matched. Use it for questions like 'which payments are stuck' or "
             "'what failed at Bank B today'; then call get_transaction for details.",
             SearchInput, SearchOut, search_transactions),
        Tool("get_money_summary",
             "The money in the whole system right now: customer money and money in transit per bank, the "
             "total (which must never change), and how many payments are in each state. Use it for system "
             "health questions such as 'is any money missing' or 'how much is in flight'.",
             NoInput, MoneySummaryOut, get_money_summary),
    ]
