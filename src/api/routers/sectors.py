"""
sectors.py
===========
Sprint 6, Day 40 — sector endpoints.

    GET /api/v1/sectors
    GET /api/v1/sectors/{sector}/companies

NOTE ON "11 sectors": the Day 40 spec text says "return all 11
sectors", but the `sectors` table's broad_sector column has exactly
10 distinct values (11 is the count of *peer groups*, a separate
grouping used by the peer-percentile module — see
src/reports/sector_report.py's module docstring from Sprint 5, which
documents the same distinction for the 10 sector PDFs). This endpoint
returns the 10 real broad_sector values; nothing was dropped.
"""

from __future__ import annotations

import sqlite3

import pandas as pd
from api_db import get_db, rows_to_dicts
from fastapi import APIRouter, Depends, HTTPException

router = APIRouter(prefix="/sectors", tags=["sectors"])


def _latest_ratios_df(conn: sqlite3.Connection) -> pd.DataFrame:
    ratios = pd.read_sql("SELECT * FROM financial_ratios WHERE net_profit_margin_pct IS NOT NULL", conn)
    return ratios.sort_values("year").groupby("company_id", as_index=False).tail(1)


@router.get("")
def list_sectors(conn: sqlite3.Connection = Depends(get_db)) -> list[dict]:
    """List sectors."""
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    market_cap = (
        pd.read_sql("SELECT company_id, year, pe_ratio FROM market_cap", conn)
        .sort_values("year")
        .groupby("company_id", as_index=False)
        .tail(1)
    )
    ratios = _latest_ratios_df(conn)

    merged = sectors.merge(
        ratios[["company_id", "return_on_equity_pct", "debt_to_equity"]], on="company_id", how="left"
    )
    merged = merged.merge(market_cap[["company_id", "pe_ratio"]], on="company_id", how="left")

    out = []
    for sector, g in merged.groupby("broad_sector"):
        out.append(
            {
                "broad_sector": sector,
                "company_count": len(g),
                "median_roe": _safe_median(g["return_on_equity_pct"]),
                "median_pe": _safe_median(g["pe_ratio"]),
                "median_de": _safe_median(g["debt_to_equity"]),
            }
        )
    return sorted(out, key=lambda r: r["broad_sector"])


def _safe_median(series: pd.Series):
    val = series.dropna().median()
    return None if pd.isna(val) else round(float(val), 4)


@router.get("/{sector}/companies")
def get_sector_companies(sector: str, conn: sqlite3.Connection = Depends(get_db)) -> list[dict]:
    """Get sector companies."""
    known = rows_to_dicts(conn.execute("SELECT DISTINCT broad_sector FROM sectors").fetchall())
    known_names = {r["broad_sector"] for r in known}
    if sector not in known_names:
        raise HTTPException(
            status_code=404, detail=f"Unknown sector '{sector}'. Known sectors: {sorted(known_names)}"
        )

    companies = rows_to_dicts(
        conn.execute(
            """
            SELECT c.id, c.company_name, s.sub_sector, s.market_cap_category
            FROM companies c
            JOIN sectors s ON s.company_id = c.id
            WHERE s.broad_sector = ?
            ORDER BY c.id
            """,
            (sector,),
        ).fetchall()
    )

    ratios = _latest_ratios_df(conn).set_index("company_id")
    for c in companies:
        if c["id"] in ratios.index:
            r = ratios.loc[c["id"]]
            c["return_on_equity_pct"] = r["return_on_equity_pct"]
            c["return_on_capital_employed_pct"] = r["return_on_capital_employed_pct"]
            c["debt_to_equity"] = r["debt_to_equity"]
            c["net_profit_margin_pct"] = r["net_profit_margin_pct"]
        else:
            c["return_on_equity_pct"] = None
            c["return_on_capital_employed_pct"] = None
            c["debt_to_equity"] = None
            c["net_profit_margin_pct"] = None

    return companies
