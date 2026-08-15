"""
screener.py
============
Sprint 6, Day 40 — GET /api/v1/screener

Query params: min_roe, max_de, min_fcf, sector, min_rev_cagr_5yr,
min_pat_cagr_5yr, max_pe. Returns a ranked company list (by
screener_composite_score, descending) with all filter metrics.
Returns HTTP 400 for invalid parameter values (non-numeric thresholds,
or an unknown sector name).

Reuses src/screener/engine.py + composite_score.py (Sprint 3) rather
than re-implementing filter logic, so the API's results are guaranteed
consistent with output/screener_output.xlsx and the dashboard's
Screener page (see tests/api/test_screener.py, which checks this
directly).
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "screener"))
from api_db import get_db
from composite_score import compute_screener_composite_score
from engine import apply_slider_filters
from snapshot import build_snapshot

router = APIRouter(tags=["screener"])

# Maps this endpoint's documented query param names to engine.py's
# internal slider keys (see SLIDER_METRICS in src/screener/engine.py).
_PARAM_TO_SLIDER = {
    "min_roe": "roe_min",
    "max_de": "de_max",
    "min_fcf": "fcf_min",
    "min_rev_cagr_5yr": "revenue_cagr_5yr_min",
    "min_pat_cagr_5yr": "pat_cagr_5yr_min",
    "max_pe": "pe_max",
}

_KNOWN_SECTORS = {
    "Communication Services",
    "Consumer Discretionary",
    "Consumer Staples",
    "Energy",
    "Financials",
    "Healthcare",
    "Industrials",
    "Information Technology",
    "Materials",
    "Real Estate",
}

_DISPLAY_COLUMNS = [
    "company_id",
    "company_name",
    "broad_sector",
    "screener_composite_score",
    "return_on_equity_pct",
    "debt_to_equity",
    "free_cash_flow_cr",
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
    "pe_ratio",
    "pb_ratio",
    "dividend_yield_pct",
    "interest_coverage",
]


def _parse_float(name: str, value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=400, detail=f"Invalid value for '{name}': {value!r} is not numeric"
        ) from exc


@router.get("/screener")
def run_screener(
    min_roe: str | None = Query(None),
    max_de: str | None = Query(None),
    min_fcf: str | None = Query(None),
    sector: str | None = Query(None),
    min_rev_cagr_5yr: str | None = Query(None),
    min_pat_cagr_5yr: str | None = Query(None),
    max_pe: str | None = Query(None),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict]:
    """Run screener."""
    raw_params = {
        "min_roe": min_roe,
        "max_de": max_de,
        "min_fcf": min_fcf,
        "min_rev_cagr_5yr": min_rev_cagr_5yr,
        "min_pat_cagr_5yr": min_pat_cagr_5yr,
        "max_pe": max_pe,
    }
    slider_values = {}
    for param_name, raw_value in raw_params.items():
        parsed = _parse_float(param_name, raw_value)
        if parsed is not None:
            slider_values[_PARAM_TO_SLIDER[param_name]] = parsed

    if sector is not None and sector not in _KNOWN_SECTORS:
        raise HTTPException(
            status_code=400, detail=f"Unknown sector '{sector}'. Known sectors: {sorted(_KNOWN_SECTORS)}"
        )

    snapshot = build_snapshot(conn)
    composite = compute_screener_composite_score(snapshot, conn, sector_relative=False)
    snapshot = snapshot.set_index("company_id")
    snapshot["screener_composite_score"] = composite
    snapshot = snapshot.reset_index()

    result = apply_slider_filters(snapshot, slider_values)
    if sector is not None:
        result = result[result["broad_sector"] == sector]

    result = result.sort_values("screener_composite_score", ascending=False)
    cols = [c for c in _DISPLAY_COLUMNS if c in result.columns]
    return result[cols].to_dict(orient="records")
