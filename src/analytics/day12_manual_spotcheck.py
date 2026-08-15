"""
day12_manual_spotcheck.py
============================
Sprint 2, Day 12 — Manual Spot-Check deliverable, made reusable.

Independently recomputes ROE and 5-year Revenue CAGR for 3 companies
directly from the raw profitandloss/balancesheet tables (bypassing the
ratio engine entirely) and compares against financial_ratios. Exit
criterion: difference must be < 0.1 percentage points.

Usage
-----
    python src/analytics/day12_manual_spotcheck.py
"""

from __future__ import annotations

import logging
import random
import sqlite3
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("analytics.spotcheck")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

TOLERANCE_PP = 0.1
RANDOM_SEED = 7  # fixed for reproducibility across reruns


def pick_companies(conn: sqlite3.Connection, n: int = 3) -> list[str]:
    """Pick companies."""
    candidates = pd.read_sql(
        "SELECT DISTINCT company_id FROM financial_ratios "
        "WHERE revenue_cagr_5yr IS NOT NULL AND return_on_equity_pct IS NOT NULL",
        conn,
    )["company_id"].tolist()
    random.seed(RANDOM_SEED)
    random.shuffle(candidates)
    return candidates[:n]


def spot_check_company(conn: sqlite3.Connection, company_id: str) -> dict:
    """Spot check company."""
    row = pd.read_sql(
        f"SELECT * FROM financial_ratios WHERE company_id='{company_id}' "
        f"AND revenue_cagr_5yr IS NOT NULL AND return_on_equity_pct IS NOT NULL "
        f"ORDER BY year DESC LIMIT 1",
        conn,
    ).iloc[0]
    year = row["year"]

    pl_row = pd.read_sql(
        f"SELECT * FROM profitandloss WHERE company_id='{company_id}' AND year='{year}'", conn
    ).iloc[0]
    bs_row = pd.read_sql(
        f"SELECT * FROM balancesheet WHERE company_id='{company_id}' AND year='{year}'", conn
    ).iloc[0]

    manual_roe = pl_row["net_profit"] / (bs_row["equity_capital"] + bs_row["reserves"]) * 100
    db_roe = row["return_on_equity_pct"]
    roe_diff = abs(manual_roe - db_roe)

    pl_hist = pd.read_sql(
        f"SELECT year, sales FROM profitandloss WHERE company_id='{company_id}' ORDER BY year", conn
    ).reset_index(drop=True)
    idx = pl_hist.index[pl_hist["year"] == year][0]
    start_sales = pl_hist.loc[idx - 5, "sales"]
    end_sales = pl_hist.loc[idx, "sales"]
    manual_cagr = ((end_sales / start_sales) ** (1 / 5) - 1) * 100
    db_cagr = row["revenue_cagr_5yr"]
    cagr_diff = abs(manual_cagr - db_cagr)

    return {
        "company_id": company_id, "year": year,
        "manual_roe_pct": round(manual_roe, 4), "db_roe_pct": round(db_roe, 4),
        "roe_diff_pp": round(roe_diff, 6),
        "manual_rev_cagr_5yr_pct": round(manual_cagr, 4), "db_rev_cagr_5yr_pct": round(db_cagr, 4),
        "cagr_diff_pp": round(cagr_diff, 6),
        "within_0.1pct_tolerance": bool(roe_diff < TOLERANCE_PP and cagr_diff < TOLERANCE_PP),
    }


def main():
    """Main."""
    conn = sqlite3.connect(DB_PATH)
    try:
        picks = pick_companies(conn)
        logger.info("Spot-check companies (seed=%d): %s", RANDOM_SEED, picks)
        results = [spot_check_company(conn, cid) for cid in picks]
    finally:
        conn.close()

    df = pd.DataFrame(results)
    path = OUTPUT_DIR / "sprint2_manual_spotcheck.csv"
    df.to_csv(path, index=False)
    logger.info("Wrote %s", path)

    all_pass = df["within_0.1pct_tolerance"].all()
    for r in results:
        logger.info(
            "%s (%s): ROE diff=%.6fpp, Rev CAGR 5yr diff=%.6fpp -> %s",
            r["company_id"], r["year"], r["roe_diff_pp"], r["cagr_diff_pp"],
            "PASS" if r["within_0.1pct_tolerance"] else "FAIL",
        )
    if all_pass:
        logger.info("EXIT CRITERION MET: all 3 companies within 0.1%% tolerance.")
    else:
        logger.error("EXIT CRITERION FAILED: at least one company exceeds 0.1%% tolerance.")


if __name__ == "__main__":
    main()
