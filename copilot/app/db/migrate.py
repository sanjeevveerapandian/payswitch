"""Applies the SQL files in app/db/migrations, in name order, once each. A tiny Flyway.

Why not Alembic: Alembic generates migrations from SQLAlchemy models; we write plain SQL with psycopg and
have one table, so a 30-line runner is simpler and does the same job as Flyway does in the Java services:
  - copilot.schema_migrations remembers which files ran;
  - each file runs in its own transaction with its bookkeeping row (all or nothing);
  - an advisory lock makes two copilot instances starting at once take turns.
"""

from pathlib import Path

import psycopg

MIGRATIONS = Path(__file__).parent / "migrations"
LOCK_ID = 7_301_501  # any fixed number; it names the lock "copilot migrations"


def migrate(conn: psycopg.Connection) -> list[str]:
    """Runs every migration not applied yet. Returns the names of the ones it ran."""
    applied_now: list[str] = []
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
        conn.execute("CREATE SCHEMA IF NOT EXISTS copilot")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS copilot.schema_migrations (
                version    VARCHAR(100) PRIMARY KEY,
                applied_at TIMESTAMPTZ  NOT NULL DEFAULT now())
        """)
        done = {row[0] for row in conn.execute("SELECT version FROM copilot.schema_migrations")}
        for file in sorted(MIGRATIONS.glob("*.sql")):
            if file.name in done:
                continue
            with conn.transaction():          # a savepoint: this file and its row commit together
                conn.execute(file.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO copilot.schema_migrations (version) VALUES (%s)", (file.name,))
            applied_now.append(file.name)
    return applied_now
