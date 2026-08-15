"""
db.py
======
Sprint 6, Day 38 — shared SQLite connection dependency for the FastAPI
server. Row factory returns dict-like rows so route handlers can
serialize straight to JSON without manual column-name bookkeeping.

check_same_thread=False: FastAPI runs sync dependencies and sync
endpoint functions in a worker threadpool, and a generator dependency's
__enter__ (where this connection is created) is not guaranteed to run
in the same threadpool thread as the endpoint function that uses it.
sqlite3's default check_same_thread=True raises ProgrammingError the
moment that happens — this was caught by the Day 43 load test (10
concurrent screener calls), which failed 9/10 with exactly that error
before this fix. Each request still gets its own fresh connection
(opened and closed per-request by get_db()), so this doesn't introduce
any actual cross-request sharing — it only relaxes sqlite3's same-
thread check for the single connection's own request lifecycle.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"


def get_connection() -> sqlite3.Connection:
    """Get connection."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: yields a connection, always closes it."""
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


def rows_to_dicts(rows) -> list[dict]:
    """Rows to dicts."""
    return [dict(r) for r in rows]
