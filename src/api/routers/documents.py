"""
documents.py
=============
Sprint 6, Day 40 — GET /api/v1/companies/{ticker}/documents

Returns annual report links with an is_url_valid flag per link.

By default is_url_valid reflects a structural check only (non-empty,
well-formed http(s) URL) — no outbound HTTP request is made. This
mirrors the dashboard's Annual Reports screen (src/dashboard/pages/
08_reports.py), which also gates any live HTTP check behind an
explicit opt-in checkbox, since the annual_report links point at
bseindia.com, a host that returns 403 for most automated clients
regardless of whether the filing itself exists. Passing
check_live=true performs a real HEAD/GET request per link (slower,
requires outbound network access to bseindia.com) and reports the
actual HTTP result instead.
"""

from __future__ import annotations

import sqlite3
from urllib.parse import urlparse

from api_db import get_db, rows_to_dicts
from fastapi import APIRouter, Depends, HTTPException, Query

router = APIRouter(tags=["documents"])

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def _looks_well_formed(url: str) -> bool:
    if not url or not isinstance(url, str):
        return False
    cleaned = url.strip().lower()
    if cleaned in ("", "null", "nan", "none"):
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _live_check(url: str) -> bool:
    try:
        import requests

        resp = requests.head(url, headers=_HEADERS, timeout=4, allow_redirects=True)
        if resp.status_code != 200:
            resp = requests.get(url, headers=_HEADERS, timeout=4, stream=True)
        return resp.status_code == 200
    except (requests.RequestException, OSError):
        return False


@router.get("/companies/{ticker}/documents")
def get_documents(
    ticker: str,
    check_live: bool = Query(False, description="Perform a real HTTP check per link (slower, needs network)"),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict]:
    """Get documents."""
    exists = conn.execute("SELECT 1 FROM companies WHERE id = ?", (ticker,)).fetchone()
    if exists is None:
        raise HTTPException(status_code=404, detail=f"Company '{ticker}' not found")

    rows = rows_to_dicts(
        conn.execute(
            "SELECT year, annual_report FROM documents WHERE company_id = ? ORDER BY year DESC", (ticker,)
        ).fetchall()
    )

    out = []
    for r in rows:
        url = r["annual_report"]
        well_formed = _looks_well_formed(url)
        is_url_valid = _live_check(url) if (check_live and well_formed) else well_formed
        out.append({"year": r["year"], "annual_report": url, "is_url_valid": is_url_valid})
    return out
