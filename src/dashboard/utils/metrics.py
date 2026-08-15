"""
metrics.py
===========
Sprint 4, Day 23 — Home screen summary KPI computation.

Pure functions, no Streamlit calls, so they're directly unit-testable.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"


def compute_home_summary(year=None) -> dict:
    """
    Returns the 6 Home-screen summary tiles:
      avg_roe, median_pe, median_de, total_companies,
      median_revenue_cagr_5yr, debt_free_count

    If `year` is given (a 'YYYY-MM' string), restricts financial_ratios
    to that year; otherwise uses each company's latest available row.
    """
    conn = sqlite3.connect(DB_PATH)
    try:
        fr = pd.read_sql("SELECT * FROM financial_ratios", conn)
        mc = pd.read_sql("SELECT * FROM market_cap", conn)
        companies = pd.read_sql("SELECT id FROM companies", conn)
    finally:
        conn.close()

    if year:
        fr_slice = fr[fr["year"] == year]
        if fr_slice.empty:
            fr_slice = fr.dropna(subset=["net_profit_margin_pct"]).sort_values("year").groupby("company_id", as_index=False).tail(1)
    else:
        fr_slice = fr.dropna(subset=["net_profit_margin_pct"]).sort_values("year").groupby("company_id", as_index=False).tail(1)

    mc_year = int(year[:4]) if year else int(mc["year"].max())
    mc_slice = mc[mc["year"] == mc_year]
    if mc_slice.empty:
        mc_slice = mc.sort_values("year").groupby("company_id", as_index=False).tail(1)

    avg_roe = fr_slice["return_on_equity_pct"].mean()
    median_pe = mc_slice["pe_ratio"].median()
    median_de = fr_slice["debt_to_equity"].median()
    total_companies = len(companies)
    median_rev_cagr_5yr = fr_slice["revenue_cagr_5yr"].median()
    debt_free_count = int((fr_slice["debt_to_equity"] == 0).sum())

    return {
        "avg_roe": avg_roe,
        "median_pe": median_pe,
        "median_de": median_de,
        "total_companies": total_companies,
        "median_revenue_cagr_5yr": median_rev_cagr_5yr,
        "debt_free_count": debt_free_count,
    }


def sector_breakdown() -> pd.DataFrame:
    """Sector breakdown."""
    conn = sqlite3.connect(DB_PATH)
    try:
        df = pd.read_sql(
            "SELECT broad_sector, COUNT(*) as count FROM sectors GROUP BY broad_sector ORDER BY count DESC",
            conn,
        )
    finally:
        conn.close()
    return df


def top5_by_composite_score() -> pd.DataFrame:
    """Top5 by composite score."""
    conn = sqlite3.connect(DB_PATH)
    try:
        fr = pd.read_sql("SELECT * FROM financial_ratios", conn)
        companies = pd.read_sql("SELECT id, company_name FROM companies", conn)
    finally:
        conn.close()

    fr_latest = (
        fr.dropna(subset=["composite_quality_score"])
        .sort_values("year")
        .groupby("company_id", as_index=False)
        .tail(1)
    )
    top5 = fr_latest.merge(companies, left_on="company_id", right_on="id", how="left")
    top5 = top5.sort_values(
        ["composite_quality_score", "return_on_equity_pct"], ascending=[False, False]
    ).head(5)
    return top5[["company_id", "company_name", "composite_quality_score"]]
