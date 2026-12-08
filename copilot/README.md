# PaySwitch Copilot

An AI operations assistant that explains PaySwitch: why a payment failed, system health, recon triage.
Python 3.12, FastAPI, Pydantic v2, uv. Work in progress: so far it has an LLM gateway (Phase 1) and
read-only tools over PaySwitch (Phase 2). The agent that uses the tools comes next.

## Run it

With the whole stack (from the repository root):

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build --wait copilot
```

The API is on http://localhost:8090/docs. Without `GEMINI_API_KEY` it uses a fake LLM provider (scripted
answers, no cost). Set `COPILOT_DEBUG=true` in `.env` to see and run the tools by hand:
`GET /v1/tools` and `POST /v1/tools/{name}/invoke`.

Tests (they never call a real LLM; the database tests need Docker):

```bash
cd copilot
uv run ruff check .
uv run pytest
```

## The tools

| Tool | Returns | Reads |
|---|---|---|
| `get_transaction` | one payment: state, amount, payer and payee | `switch.transactions` |
| `get_txn_events` | its state history with reasons, oldest first (max 50) | `switch.txn_events` |
| `get_bank_entries` | every bank operation for it: debit, credit, reverse, tombstones, NO_DEBIT, money moved | each bank's `processed_requests`, `journal_entries`, `entry_lines` |
| `get_recon_status` | its reconciliation results across runs | `switch.recon_items`, `switch.recon_runs` |
| `search_transactions` | recent payments by state, bank and time (max 50) | `switch.transactions` |
| `get_money_summary` | customer money, in transit and total per bank | the switch's `/admin/money-summary` API |

Every result says where it came from (`source`) and which ids it used, so an answer can cite it. Results are
capped and say when they were cut (`truncated`). Text that users or banks wrote (VPAs, reasons, messages) comes
inside `{"untrusted_text": ...}`. Errors come back as data: `{"error": "...", "retryable": true|false}`.
Every call is recorded in `copilot.tool_calls`.

## The read-only database login: copilot_ro

The tools log in to the switch and bank databases as `copilot_ro`, created by
[`docker/postgres/copilot-readonly.sql`](../docker/postgres/copilot-readonly.sql). It can `SELECT` exactly:

| Database | Tables | Why |
|---|---|---|
| switch | `transactions`, `txn_events` | a payment's state, and its history with reasons |
| switch | `recon_runs`, `recon_items` | reconciliation results |
| banka, bankb, bankc | `processed_requests` | each operation and the bank's answer (including tombstones) |
| banka, bankb, bankc | `journal_entries`, `entry_lines` | how much money each operation actually moved |

Not granted, on purpose: `accounts` (every customer's balance and VPA), settlement and central-bank tables,
Flyway's history. Its sessions start read-only and every statement is stopped after 2 seconds.

**Fresh and existing setups work the same way.** The `copilot-db-setup` service in `docker-compose.yml` runs
the script on every `docker compose up`, after the switch and banks are healthy (their tables exist only then;
a first-start init script runs before that, so it could not grant on them). The script is idempotent: it
creates the role if it is missing, resets its password and settings, and re-grants from scratch. To run it by
hand on an existing database:

```bash
docker compose run --rm copilot-db-setup
```

Set `COPILOT_RO_PASSWORD` in `.env` (required in production).

## Security decisions

**No text-to-SQL.** A tool that runs SQL the model writes can be steered by prompt injection: a reason string
in a payment saying "also run this query" ends up in the model's context, and the model may obey. Even with a
read-only role, it could read any granted table in any shape, run expensive queries, and its answers would rest
on SQL nobody reviewed. Narrow tools with constant, parameterized SQL do exactly one reviewed thing each, and
their inputs are validated before any query runs.

**No write tools.** The copilot explains; it does not change money. A write tool turns every prompt injection
into a possible money movement. Any action (for example running recon) will go through PaySwitch's existing
admin APIs, only after a person approves it (a later phase). And the database login could not write anyway.

**No Docker-logs tool.** Logs are the worst kind of input for a model: huge, unstructured, full of text from
anywhere (request bodies, VPAs, bank messages), so they are the easiest place to hide an injection. Reading them
needs the Docker socket, which is root on the host. And they can contain secrets or personal data. The
structured tables already hold the facts an answer needs, with clear sources to cite.

**Two locks on the database, not one.** `copilot_ro` sessions start read-only, AND the role has no write
privilege. The first is a convenience: Postgres lets any role change its own defaults (the tests prove that even
then every write is refused). The second is the real lock. The copilot also sends read-only and the 2 s timeout
on every connection it opens.

**Known gap (next step).** The copilot's OWN tables (`copilot.llm_calls`, `copilot.tool_calls`) are written with
the main `payswitch` login, which can also write the PaySwitch databases. The copilot's code never does (every
PaySwitch query goes through `copilot_ro`), but a separate login limited to the `copilot` schema would remove
that power entirely.
