"""
valuation.py
=============
Sprint 4, Day 26 — Valuation Module.

Uses market_cap.xlsx (loaded as the `market_cap` table) plus
financial_ratios (for FCF) to compute:
  - FCF Yield = FCF / market_cap_crore * 100
  - Sector median P/E (latest year, per broad_sector)
  - Overvaluation flag: P/E > sector_median * 1.5 -> 'Caution'
                         P/E < sector_median * 0.7 -> 'Discount'
                         otherwise                  -> 'Fair'

Outputs:
  - output/valuation_summary.xlsx  (all 92 companies)
  - output/valuation_flags.csv     (Caution/Discount companies only)

NOTE ON 5yr_median_PE: the spec's output column list includes
"5yr_median_PE" without further formula detail. We compute it as the
company's own trailing 5-year median P/E from market_cap (2019-2024
inclusive is 6 years available; we use the most recent 5 of those),
which is what "5yr_median_PE" most naturally means for a single
company's own history — distinct from "sector median P/E" (a
cross-sectional benchmark for THIS year, used for the flag itself).
Both are included as separate, clearly-named columns.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("analytics.valuation")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CAUTION_MULTIPLIER = 1.5
DISCOUNT_MULTIPLIER = 0.7


def load_inputs(conn: sqlite3.Connection):
    """Load inputs."""
    companies = pd.read_sql("SELECT id, company_name FROM companies", conn)
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    market_cap = pd.read_sql("SELECT * FROM market_cap", conn)
    fr = pd.read_sql(
        "SELECT company_id, year, free_cash_flow_cr FROM financial_ratios", conn
    )
    return companies, sectors, market_cap, fr


def compute_valuation(conn: sqlite3.Connection) -> pd.DataFrame:
    """Compute valuation."""
    companies, sectors, market_cap, fr = load_inputs(conn)

    latest_year = market_cap["year"].max()
    latest_mc = market_cap[market_cap["year"] == latest_year].copy()

    # 5-year median P/E per company (most recent 5 of the available years)
    five_yr_median = (
        market_cap.sort_values("year")
        .groupby("company_id")
        .apply(lambda g: g.tail(5)["pe_ratio"].median())
        .rename("5yr_median_PE")
        .reset_index()
    )

    df = latest_mc.merge(companies, left_on="company_id", right_on="id", how="left")
    df = df.merge(sectors, on="company_id", how="left")
    df = df.merge(five_yr_median, on="company_id", how="left")

    # Latest-year FCF per company (matched to the market_cap latest year's
    # closest available financial_ratios year — FCF is annual-statement-
    # based while market_cap is a plain calendar year)
    fr_latest = (
        fr.dropna(subset=["free_cash_flow_cr"])
        .sort_values("year")
        .groupby("company_id", as_index=False)
        .tail(1)
    )
    df = df.merge(fr_latest[["company_id", "free_cash_flow_cr"]], on="company_id", how="left")

    df["FCF_yield_pct"] = df.apply(
        lambda r: (r["free_cash_flow_cr"] / r["market_cap_crore"] * 100)
        if pd.notna(r["free_cash_flow_cr"]) and pd.notna(r["market_cap_crore"]) and r["market_cap_crore"] != 0
        else None,
        axis=1,
    )

    # Sector median P/E, latest year
    sector_median_pe = df.groupby("broad_sector")["pe_ratio"].median().rename("sector_median_pe")
    df = df.merge(sector_median_pe, on="broad_sector", how="left")

    df["PE_vs_sector_median_pct"] = df.apply(
        lambda r: ((r["pe_ratio"] - r["sector_median_pe"]) / r["sector_median_pe"] * 100)
        if pd.notna(r["pe_ratio"]) and pd.notna(r["sector_median_pe"]) and r["sector_median_pe"] != 0
        else None,
        axis=1,
    )

    def _flag(row):
        pe, med = row["pe_ratio"], row["sector_median_pe"]
        if pd.isna(pe) or pd.isna(med) or med == 0:
            return "N/A"
        if pe > med * CAUTION_MULTIPLIER:
            return "Caution"
        if pe < med * DISCOUNT_MULTIPLIER:
            return "Discount"
        return "Fair"

    df["flag"] = df.apply(_flag, axis=1)

    out = df.rename(columns={
        "id": "company_id_dup",  # avoid collision; company_id is already present
        "pe_ratio": "PE",
        "pb_ratio": "PB",
        "ev_ebitda": "EV_EBITDA",
        "broad_sector": "sector",
    })[[
        "company_id", "company_name", "sector", "PE", "PB", "EV_EBITDA",
        "FCF_yield_pct", "5yr_median_PE", "sector_median_pe", "PE_vs_sector_median_pct", "flag",
    ]].rename(columns={"sector_median_pe": "sector_median_PE"})

    return out.sort_values("company_id").reset_index(drop=True)


def write_outputs(df: pd.DataFrame):
    """Write outputs."""
    summary_path = OUTPUT_DIR / "valuation_summary.xlsx"
    df.to_excel(summary_path, index=False, sheet_name="Valuation Summary")
    logger.info("Wrote %s (%d rows)", summary_path, len(df))

    flags_path = OUTPUT_DIR / "valuation_flags.csv"
    flagged = df[df["flag"].isin(["Caution", "Discount"])].copy()
    flagged.to_csv(flags_path, index=False)
    logger.info("Wrote %s (%d flagged companies)", flags_path, len(flagged))


def main():
    """Main."""
    conn = sqlite3.connect(DB_PATH)
    try:
        df = compute_valuation(conn)
    finally:
        conn.close()

    write_outputs(df)

    n = len(df)
    logger.info("valuation_summary.xlsx row count: %d (exit criterion: == 92)", n)
    if n == 92:
        logger.info("EXIT CRITERION MET: 92 rows.")
    else:
        logger.error("EXIT CRITERION FAILED: expected 92 rows, got %d", n)

    counts = df["flag"].value_counts()
    logger.info("Flag distribution: %s", counts.to_dict())


if __name__ == "__main__":
    main()
