"""
valuation.py
=============
Sprint 6, Day 40 — GET /api/v1/market-cap/{ticker}

Returns the historical valuation multiples (P/E, P/B, EV/EBITDA,
dividend yield) from the `market_cap` table — a SIMULATED dataset
(see .env's SIMULATED_DATA_FLAG and the Dataset Catalogue), spanning
2019-2024, flagged as such in the response.
"""

from __future__ import annotations

import sqlite3

from api_db import get_db, rows_to_dicts
from fastapi import APIRouter, Depends, HTTPException

router = APIRouter(tags=["valuation"])


@router.get("/market-cap/{ticker}")
def get_market_cap_history(ticker: str, conn: sqlite3.Connection = Depends(get_db)) -> dict:
    """Get market cap history."""
    exists = conn.execute("SELECT 1 FROM companies WHERE id = ?", (ticker,)).fetchone()
    if exists is None:
        raise HTTPException(status_code=404, detail=f"Company '{ticker}' not found")

    rows = rows_to_dicts(
        conn.execute(
            """
            SELECT year, market_cap_crore, enterprise_value_crore, pe_ratio, pb_ratio,
                   ev_ebitda, dividend_yield_pct
            FROM market_cap
            WHERE company_id = ?
            ORDER BY year
            """,
            (ticker,),
        ).fetchall()
    )
    return {"company_id": ticker, "simulated_data": True, "history": rows}
