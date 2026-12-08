"""Read-only connections to PaySwitch: one connection pool per database (switch, banka, bankb, bankc).

All of them log in as copilot_ro. The database already forces read-only sessions and a 2 s statement
timeout for that role; the same two settings are ALSO sent by the client on every connection, so the copilot
stays read-only even against a database where the role was set up differently (defence in depth).
"""

import asyncio
from collections.abc import Sequence
from typing import Any

from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# Bank codes as the switch stores them (payer_bank / payee_bank) -> database name.
BANK_DATABASES = {"BANKA": "banka", "BANKB": "bankb", "BANKC": "bankc"}
SESSION_OPTIONS = "-c default_transaction_read_only=on -c statement_timeout=2000"


class ReadOnlyDatabases:
    """Holds the pools. `query` runs one parameterized SELECT and returns rows as dicts."""

    def __init__(self, conninfo_by_db: dict[str, str], max_size: int = 4):
        self._pools = {
            db: ConnectionPool(info, min_size=0, max_size=max_size, open=True,
                               kwargs={"options": SESSION_OPTIONS, "autocommit": True, "row_factory": dict_row})
            for db, info in conninfo_by_db.items()
        }

    @classmethod
    def for_server(cls, host: str, port: int, user: str, password: str) -> "ReadOnlyDatabases":
        names = ["switch", *BANK_DATABASES.values()]
        return cls({db: make_conninfo(host=host, port=port, user=user, password=password, dbname=db) for db in names})

    @property
    def databases(self) -> list[str]:
        return list(self._pools)

    async def query(self, db: str, sql: str, params: Sequence[Any] | dict[str, Any] = ()) -> list[dict[str, Any]]:
        """Runs in a worker thread so the event loop never blocks. `sql` must be a constant string: every value
        goes in `params`, which the driver sends separately from the SQL (no string building, no injection)."""
        return await asyncio.to_thread(self._query, db, sql, params)

    def _query(self, db: str, sql: str, params: Sequence[Any] | dict[str, Any]) -> list[dict[str, Any]]:
        with self._pools[db].connection(timeout=5) as conn:
            return conn.execute(sql, params).fetchall()

    def close(self) -> None:
        for pool in self._pools.values():
            pool.close()
