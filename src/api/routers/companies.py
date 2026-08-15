"""
companies.py
=============
Sprint 6, Day 39 — company data endpoints.

    GET /api/v1/companies
    GET /api/v1/companies/{ticker}
    GET /api/v1/companies/{ticker}/pl
    GET /api/v1/companies/{ticker}/bs
    GET /api/v1/companies/{ticker}/cashflow
    GET /api/v1/companies/{ticker}/ratios
    GET /api/v1/companies/{ticker}/tearsheet
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from api_db import get_db, rows_to_dicts
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

router = APIRouter(prefix="/companies", tags=["companies"])

PROJECT_ROOT = Path(__file__).resolve().parents[3]
TEARSHEETS_DIR = PROJECT_ROOT / "reports" / "tearsheets"


def _company_exists(conn: sqlite3.Connection, ticker: str) -> bool:
    row = conn.execute("SELECT 1 FROM companies WHERE id = ?", (ticker,)).fetchone()
    return row is not None


def _require_company(conn: sqlite3.Connection, ticker: str) -> None:
    if not _company_exists(conn, ticker):
        raise HTTPException(status_code=404, detail=f"Company '{ticker}' not found")


def _apply_year_range(rows: list[dict], from_year: str | None, to_year: str | None) -> list[dict]:
    """Filters a list of {year: 'YYYY-MM', ...} dicts to [from_year, to_year]
    inclusive. 'YYYY-MM' strings sort lexically the same as chronologically,
    so plain string comparison is correct here."""
    if from_year:
        rows = [r for r in rows if r["year"] >= from_year]
    if to_year:
        rows = [r for r in rows if r["year"] <= to_year]
    return rows


@router.get("")
def list_companies(
    sector: str | None = Query(None, description="Filter by broad_sector"),
    market_cap_category: str | None = Query(None, description="Filter by market_cap_category"),
    search: str | None = Query(None, description="Partial match on company name or ticker"),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict]:
    """List companies."""
    query = """
        SELECT c.id, c.company_name, s.broad_sector, s.sub_sector, s.market_cap_category
        FROM companies c
        LEFT JOIN sectors s ON s.company_id = c.id
        ORDER BY c.id
    """
    companies = rows_to_dicts(conn.execute(query).fetchall())

    # Latest-complete-year ROE/ROCE per company (gated on net_profit_margin_pct
    # to skip near-empty interim rows — see src/analytics/clustering.py's
    # latest_complete_year() for the same pattern and its rationale).
    ratio_rows = rows_to_dicts(
        conn.execute(
            "SELECT company_id, year, return_on_equity_pct, return_on_capital_employed_pct "
            "FROM financial_ratios WHERE net_profit_margin_pct IS NOT NULL"
        ).fetchall()
    )
    latest_ratio: dict[str, dict] = {}
    for r in ratio_rows:
        cid = r["company_id"]
        if cid not in latest_ratio or r["year"] > latest_ratio[cid]["year"]:
            latest_ratio[cid] = r

    for c in companies:
        r = latest_ratio.get(c["id"])
        c["roe_pct"] = r["return_on_equity_pct"] if r else None
        c["roce_pct"] = r["return_on_capital_employed_pct"] if r else None

    if sector:
        companies = [c for c in companies if (c["broad_sector"] or "").lower() == sector.lower()]
    if market_cap_category:
        companies = [
            c for c in companies if (c["market_cap_category"] or "").lower() == market_cap_category.lower()
        ]
    if search:
        needle = search.lower()
        companies = [
            c for c in companies if needle in c["id"].lower() or needle in (c["company_name"] or "").lower()
        ]

    return companies


@router.get("/{ticker}")
def get_company(ticker: str, conn: sqlite3.Connection = Depends(get_db)) -> dict:
    """Get company."""
    row = conn.execute("SELECT * FROM companies WHERE id = ?", (ticker,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Company '{ticker}' not found")
    profile = dict(row)

    sector_row = conn.execute("SELECT * FROM sectors WHERE company_id = ?", (ticker,)).fetchone()
    profile["sector"] = dict(sector_row) if sector_row else None

    ratio_row = conn.execute(
        "SELECT * FROM financial_ratios WHERE company_id = ? AND net_profit_margin_pct IS NOT NULL "
        "ORDER BY year DESC LIMIT 1",
        (ticker,),
    ).fetchone()
    profile["latest_ratios"] = dict(ratio_row) if ratio_row else None

    return profile


@router.get("/{ticker}/pl")
def get_profit_and_loss(
    ticker: str,
    from_year: str | None = Query(None, description="YYYY-MM"),
    to_year: str | None = Query(None, description="YYYY-MM"),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict]:
    """Get profit and loss."""
    _require_company(conn, ticker)
    rows = rows_to_dicts(
        conn.execute("SELECT * FROM profitandloss WHERE company_id = ? ORDER BY year", (ticker,)).fetchall()
    )
    return _apply_year_range(rows, from_year, to_year)


@router.get("/{ticker}/bs")
def get_balance_sheet(
    ticker: str,
    from_year: str | None = Query(None, description="YYYY-MM"),
    to_year: str | None = Query(None, description="YYYY-MM"),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict]:
    """Get balance sheet."""
    _require_company(conn, ticker)
    rows = rows_to_dicts(
        conn.execute("SELECT * FROM balancesheet WHERE company_id = ? ORDER BY year", (ticker,)).fetchall()
    )
    return _apply_year_range(rows, from_year, to_year)


@router.get("/{ticker}/cashflow")
def get_cashflow(
    ticker: str,
    from_year: str | None = Query(None, description="YYYY-MM"),
    to_year: str | None = Query(None, description="YYYY-MM"),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict]:
    """Get cashflow."""
    _require_company(conn, ticker)
    rows = rows_to_dicts(
        conn.execute("SELECT * FROM cashflow WHERE company_id = ? ORDER BY year", (ticker,)).fetchall()
    )
    return _apply_year_range(rows, from_year, to_year)


@router.get("/{ticker}/ratios")
def get_ratios(
    ticker: str,
    year: str | None = Query(None, description="Single year, YYYY-MM. Omit for full history."),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict]:
    """Get ratios."""
    _require_company(conn, ticker)
    if year:
        rows = rows_to_dicts(
            conn.execute(
                "SELECT * FROM financial_ratios WHERE company_id = ? AND year = ?", (ticker, year)
            ).fetchall()
        )
    else:
        rows = rows_to_dicts(
            conn.execute("SELECT * FROM financial_ratios WHERE company_id = ? ORDER BY year", (ticker,)).fetchall()
        )
    return rows


@router.get("/{ticker}/tearsheet")
def get_tearsheet(ticker: str, conn: sqlite3.Connection = Depends(get_db)) -> FileResponse:
    """Get tearsheet."""
    _require_company(conn, ticker)
    pdf_path = TEARSHEETS_DIR / f"{ticker}_tearsheet.pdf"
    if not pdf_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"No tearsheet available for '{ticker}' (see output/skipped_tearsheets.csv)",
        )
    return FileResponse(path=pdf_path, media_type="application/pdf", filename=pdf_path.name)
