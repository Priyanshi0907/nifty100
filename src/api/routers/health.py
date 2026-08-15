"""
health.py
==========
Sprint 6, Day 38 — GET /api/v1/health

Returns application status, a row count for every table currently in
nifty100.db (the Sprint 1 schema specified 10 tables; the database now
has 14 after Sprint 2's financial_ratios, Sprint 3's peer_percentiles,
etc. — all are reported here for a complete picture), process uptime,
and a version string.
"""

from __future__ import annotations

import sqlite3
import time

from api_db import get_db
from fastapi import APIRouter, Depends

router = APIRouter(tags=["health"])

_START_TIME = time.time()
API_VERSION = "1.0.0"


@router.get("/health")
def health(conn: sqlite3.Connection = Depends(get_db)) -> dict:
    """Health."""
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [r[0] for r in cur.fetchall()]

    db_row_counts = {}
    for table in tables:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        db_row_counts[table] = count

    return {
        "status": "ok",
        "db_row_counts": db_row_counts,
        "uptime_seconds": round(time.time() - _START_TIME, 2),
        "version": API_VERSION,
    }
