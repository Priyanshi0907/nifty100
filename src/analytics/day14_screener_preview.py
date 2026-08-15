"""
day14_screener_preview.py
============================
Sprint 2, Day 14 — Screener Preview deliverable, made reusable.

Quick filter: ROE > 15% AND D/E < 1, using each company's latest
company-year with complete data. Exit criterion: result count between
15 and 50, and the list should make business sense (spot-checked in
docs/sprint_retros/sprint2_retro.md).

Usage
-----
    python src/analytics/day14_screener_preview.py
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("analytics.screener_preview")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MIN_RESULTS, MAX_RESULTS = 15, 50

# Known data-quality-affected tickers (see Sprint 2 retro, item 3): their
# ROE/ROCE is implausibly inflated by a near-zero balance-sheet
# denominator. Flagged in output, NOT silently dropped — a real
# screener should let the analyst decide, not hide the data.
KNOWN_DISTORTED_TICKERS = {"BEL", "HAL", "INDIGO", "ICICIPRULI", "HDFCLIFE"}


def main():
    """Main."""
    conn = sqlite3.connect(DB_PATH)
    try:
        fr = pd.read_sql("SELECT company_id, year, return_on_equity_pct, debt_to_equity FROM financial_ratios", conn)
        complete = fr.dropna(subset=["return_on_equity_pct", "debt_to_equity"])
        latest = complete.sort_values("year").groupby("company_id", as_index=False).tail(1)

        screener = latest[(latest["return_on_equity_pct"] > 15) & (latest["debt_to_equity"] < 1)]
        companies = pd.read_sql("SELECT id, company_name FROM companies", conn)
        screener = screener.merge(companies, left_on="company_id", right_on="id")
        screener = screener.sort_values("return_on_equity_pct", ascending=False)
        screener["data_quality_flag"] = screener["company_id"].isin(KNOWN_DISTORTED_TICKERS)
    finally:
        conn.close()

    path = OUTPUT_DIR / "sprint2_screener_preview.csv"
    screener.to_csv(path, index=False)
    logger.info("Wrote %s (%d companies)", path, len(screener))

    n = len(screener)
    if MIN_RESULTS <= n <= MAX_RESULTS:
        logger.info("EXIT CRITERION MET: result count %d is within [%d, %d]", n, MIN_RESULTS, MAX_RESULTS)
    else:
        logger.error("EXIT CRITERION FAILED: result count %d outside [%d, %d]", n, MIN_RESULTS, MAX_RESULTS)

    flagged = screener[screener["data_quality_flag"]]
    if len(flagged):
        logger.warning(
            "%d result(s) carry a known data-quality flag (implausible ROCE/ROE denominator): %s",
            len(flagged), flagged["company_id"].tolist(),
        )


if __name__ == "__main__":
    main()
