"""copilot_ro can read what the tools need and NOTHING else. Every check uses a plain connection WITHOUT the
copilot's client-side read-only options, so it proves what the database role itself enforces."""

import psycopg
import pytest
from psycopg import errors

pytestmark = pytest.mark.postgres

GRANTED = {
    "switch": ["transactions", "txn_events", "recon_runs", "recon_items"],
    "banka": ["processed_requests", "journal_entries", "entry_lines"],
    "bankb": ["processed_requests", "journal_entries", "entry_lines"],
    "bankc": ["processed_requests", "journal_entries", "entry_lines"],
}
WRITES = {
    "switch": ["INSERT INTO txn_events (txn_id, to_state, reason) VALUES ('X', 'FAILED', 'x')",
               "UPDATE transactions SET state = 'SUCCESS'",
               "DELETE FROM recon_items"],
    "banka": ["INSERT INTO processed_requests (txn_id, op_type, status) VALUES ('X', 'DEBIT', 'PENDING')",
              "UPDATE entry_lines SET amount = 1",
              "DELETE FROM journal_entries"],
}
WRITES["bankb"] = WRITES["banka"]
WRITES["bankc"] = WRITES["banka"]


@pytest.mark.parametrize("db", list(GRANTED))
def test_copilot_ro_can_read_every_granted_table(payswitch_db, db):
    with payswitch_db.as_copilot_ro(db) as conn:
        for table in GRANTED[db]:
            conn.execute(f"SELECT count(*) FROM {table}").fetchone()        # no error = allowed


@pytest.mark.parametrize("db", list(WRITES))
def test_writes_fail_even_when_the_session_switches_read_only_off(payswitch_db, db):
    with payswitch_db.as_copilot_ro(db) as conn:
        for sql in WRITES[db]:
            # Lock 1: every copilot_ro session starts read-only.
            with pytest.raises(errors.ReadOnlySqlTransaction):
                conn.execute(sql)
        # Lock 2: a session CAN turn read-only off for itself, but the role has no write privilege at all.
        conn.execute("SET default_transaction_read_only = off")
        for sql in WRITES[db]:
            with pytest.raises(errors.InsufficientPrivilege):
                conn.execute(sql)


@pytest.mark.parametrize(("db", "table"), [("banka", "accounts"), ("bankb", "settlement_advices"),
                                           ("switch", "settlement_cycles"), ("switch", "central_accounts"),
                                           ("switch", "net_positions")])
def test_tables_that_were_not_granted_cannot_be_read(payswitch_db, db, table):
    with payswitch_db.as_copilot_ro(db) as conn, pytest.raises(errors.InsufficientPrivilege):
        conn.execute(f"SELECT * FROM {table} LIMIT 1")


def test_a_slow_query_is_killed_by_the_2s_statement_timeout(payswitch_db):
    with payswitch_db.as_copilot_ro("switch") as conn, pytest.raises(errors.QueryCanceled):
        conn.execute("SELECT pg_sleep(3)")


def test_copilot_ro_cannot_create_tables(payswitch_db):
    with payswitch_db.as_copilot_ro("switch") as conn:
        conn.execute("SET default_transaction_read_only = off")
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute("CREATE TABLE public.sneaky (id int)")


def test_relaxing_its_own_defaults_still_does_not_let_copilot_ro_write(payswitch_db):
    # Postgres lets ANY role change its own defaults (ALTER ROLE <itself> SET ...). So the read-only default
    # and the 2 s timeout are a convenience, not the real lock. The real lock is the missing privileges:
    # even with both defaults switched off, in a brand-new session, every write is still refused.
    try:
        with payswitch_db.as_copilot_ro("switch") as conn:
            conn.execute("SET default_transaction_read_only = off")
            conn.execute("ALTER ROLE copilot_ro SET default_transaction_read_only = off")
            conn.execute("ALTER ROLE copilot_ro SET statement_timeout = 0")
        with payswitch_db.as_copilot_ro("switch") as fresh:           # new session: the relaxed defaults apply
            assert fresh.execute("SHOW default_transaction_read_only").fetchone()[0] == "off"
            with pytest.raises(errors.InsufficientPrivilege):
                fresh.execute("UPDATE transactions SET state = 'SUCCESS'")
    finally:
        payswitch_db.run_setup()                                       # what every "compose up" does
    with payswitch_db.as_copilot_ro("switch") as restored:
        assert restored.execute("SHOW statement_timeout").fetchone()[0] == "2s"


def test_the_setup_script_is_idempotent(payswitch_db):
    # The fixture ran it once. Running it again (like every "docker compose up" does) must succeed and leave
    # exactly the same role: still one copilot_ro, still able to read, still unable to write.
    payswitch_db.run_setup()

    with payswitch_db.admin("postgres") as conn:
        assert conn.execute("SELECT count(*) FROM pg_roles WHERE rolname = 'copilot_ro'").fetchone()[0] == 1
    with payswitch_db.as_copilot_ro("switch") as conn:
        conn.execute("SELECT count(*) FROM transactions").fetchone()
        conn.execute("SET default_transaction_read_only = off")
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute("DELETE FROM transactions")


def test_a_wrong_password_is_refused(payswitch_db):
    with pytest.raises(psycopg.OperationalError):
        psycopg.connect(host=payswitch_db.host, port=payswitch_db.port, user="copilot_ro", password="wrong",
                        dbname="switch").close()
