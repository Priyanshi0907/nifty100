"""
snapshot.py
============
Sprint 3 — Company-level snapshot builder.

The screener and peer-comparison modules both need ONE row per company
combining the latest available data across financial_ratios (annual,
year='YYYY-MM'), market_cap (annual, year=calendar int), and
profitandloss (for raw sales figures). This module builds that
snapshot once so every downstream module (engine.py, peer.py,
export scripts) works off the same consistent view.

Join strategy: for each company, independently take the LATEST row
with non-null core data from financial_ratios and the LATEST row from
market_cap, then join on company_id only (not on year) — the two
tables use different year granularities/vintages (financial_ratios is
tied to fiscal-year-end statements, market_cap is a simulated calendar-
year valuation series), so an exact year match would silently drop
valid company data for no analytical benefit. This mirrors how a
"current snapshot" screener works in practice: it shows the most
recent known value of each metric, not a strictly single-vintage
cross-section.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"

# Only net_profit_margin_pct is required to gate snapshot inclusion —
# it only needs P&L data, which all 92 companies have. return_on_equity_pct
# and debt_to_equity are intentionally NOT required here: SBIN (State
# Bank of India) has ZERO balancesheet.xlsx rows across all years — a
# genuine source-data gap, not a loader defect — which makes ROE/ROCE/
# D/E/Asset Turnover legitimately unavailable for it. Requiring those
# columns here would silently drop SBIN, a Nifty 100 heavyweight and
# the benchmark company for the "Public Sector Banks" peer group, from
# every downstream module. Instead we keep SBIN in the snapshot with
# those fields as None, and let each filter/percentile computation
# handle the missing values on their own terms (a None ROE simply fails
# an "ROE > x" filter, which is the correct, honest behaviour — see
# docs/sprint_retros/sprint3_retro.md).
CORE_FR_COLUMNS = ["net_profit_margin_pct"]


def build_snapshot(conn: sqlite3.Connection) -> pd.DataFrame:
    """Build snapshot."""
    companies = pd.read_sql("SELECT * FROM companies", conn)
    sectors = pd.read_sql("SELECT company_id, broad_sector, sub_sector FROM sectors", conn)
    fr = pd.read_sql("SELECT * FROM financial_ratios", conn)
    mc = pd.read_sql("SELECT * FROM market_cap", conn)
    pl = pd.read_sql("SELECT company_id, year, sales, net_profit, dividend_payout FROM profitandloss", conn)

    # Latest complete financial_ratios row per company
    fr_complete = fr.dropna(subset=CORE_FR_COLUMNS)
    fr_latest = fr_complete.sort_values("year").groupby("company_id", as_index=False).tail(1)

    # Attach the raw sales / net_profit for that same (company_id, year)
    fr_latest = fr_latest.merge(pl, on=["company_id", "year"], how="left", suffixes=("", "_pl"))

    # Latest market_cap row per company
    mc_latest = mc.sort_values("year").groupby("company_id", as_index=False).tail(1)
    mc_latest = mc_latest.rename(columns={"year": "market_cap_year"})

    snapshot = fr_latest.merge(mc_latest, on="company_id", how="left", suffixes=("", "_mc"))
    snapshot = snapshot.merge(companies[["id", "company_name", "face_value"]], left_on="company_id", right_on="id", how="left")
    snapshot = snapshot.merge(sectors, on="company_id", how="left")

    return snapshot.reset_index(drop=True)


def load_snapshot() -> pd.DataFrame:
    """Load snapshot."""
    conn = sqlite3.connect(DB_PATH)
    try:
        return build_snapshot(conn)
    finally:
        conn.close()
