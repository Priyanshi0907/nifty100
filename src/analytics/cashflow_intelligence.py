"""
cashflow_intelligence.py
=========================
Sprint 5, Day 31/32 — Cash Flow Intelligence Module + Capital
Allocation Report.

Builds the company-level Cash Flow Intelligence summary on top of the
pure functions already implemented in cashflow_kpis.py (Sprint 2,
Day 11) and the row-level capital_allocation.csv it already produces
(Sprint 2, Day 12). This module does NOT recompute the per-row
classifier — it aggregates what Sprint 2 already validated to the
company level and adds the two new Day 31 detectors (distress /
deleveraging) plus the Day 32 pattern-change report.

Day 31 — Cash Flow Intelligence
--------------------------------
  - cfo_quality_score / cfo_quality_label   (reused from cashflow_kpis)
  - capex_intensity_pct / capex_label       (reused from cashflow_kpis)
  - fcf_cagr_5yr                            (new: cagr.py applied to FCF)
  - fcf_conversion_pct                      (reused from cashflow_kpis)
  - distress_flag: CFO < 0 AND CFF > 0 in latest year
  - deleveraging_flag: CFF < 0 AND borrowings declining YoY

Day 32 — Capital Allocation Report
------------------------------------
  - Verifies capital_allocation.csv covers all 92 companies
  - Latest-year pattern distribution summary (logged)
  - output/pattern_changes.csv: every year-over-year pattern change,
    company by company

Outputs
-------
  - output/cashflow_intelligence.xlsx  (92 rows)
  - output/distress_alerts.csv
  - output/pattern_changes.csv

Usage
-----
    python src/analytics/cashflow_intelligence.py
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pandas as pd

from cagr import cagr_for_windows

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("analytics.cashflow_intelligence")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def load_inputs(conn: sqlite3.Connection):
    """Load inputs."""
    ratios = pd.read_sql(
        "SELECT company_id, year, cfo_quality_score, cfo_quality_label, capex_intensity_pct, "
        "capex_intensity_label, free_cash_flow_cr, fcf_conversion_pct FROM financial_ratios", conn
    )
    cashflow = pd.read_sql("SELECT company_id, year, operating_activity, financing_activity FROM cashflow", conn)
    balancesheet = pd.read_sql("SELECT company_id, year, borrowings FROM balancesheet", conn)
    profitandloss = pd.read_sql("SELECT company_id, year, net_profit FROM profitandloss", conn)
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    companies = pd.read_sql("SELECT id AS company_id, company_name FROM companies", conn)
    capital_alloc = pd.read_csv(OUTPUT_DIR / "capital_allocation.csv")
    return ratios, cashflow, balancesheet, profitandloss, sectors, companies, capital_alloc


def verify_capital_allocation_coverage(capital_alloc: pd.DataFrame, companies: pd.DataFrame) -> None:
    """Day 32: verify capital_allocation.csv from Sprint 2 covers all 92 companies."""
    covered = set(capital_alloc["company_id"].unique())
    expected = set(companies["company_id"])
    missing = sorted(expected - covered)
    if missing:
        logger.error("capital_allocation.csv is MISSING companies: %s", missing)
    else:
        logger.info(
            "capital_allocation.csv coverage verified: all %d companies present, %d company-year rows total.",
            len(expected), len(capital_alloc),
        )


def latest_pattern_distribution(capital_alloc: pd.DataFrame) -> pd.Series:
    """Distribution of the latest REAL (non-'No Data') pattern per company —
    see latest_real_pattern() for why 'No Data' periods are excluded."""
    return latest_real_pattern(capital_alloc).value_counts()


def compute_fcf_cagr_5yr(ratios: pd.DataFrame) -> pd.Series:
    """FCF 5yr CAGR per company, reusing cagr_for_windows on the free_cash_flow_cr series."""
    out = {}
    for company_id, g in ratios.dropna(subset=["free_cash_flow_cr"]).groupby("company_id"):
        pairs = list(zip(g["year"], g["free_cash_flow_cr"]))
        result = cagr_for_windows(pairs, windows=(5,))
        out[company_id] = result[5][0]  # value only, drop flag
    return pd.Series(out, name="fcf_cagr_5yr")


def compute_distress_and_deleveraging(cashflow: pd.DataFrame, balancesheet: pd.DataFrame) -> pd.DataFrame:
    """
    distress_flag: CFO < 0 AND CFF > 0 in the latest reported year.
    deleveraging_flag: CFF < 0 AND borrowings(latest) < borrowings(prior year).
    """
    cf_latest = cashflow.sort_values("year").groupby("company_id", as_index=False).tail(1)
    cf_latest = cf_latest.rename(columns={"operating_activity": "cfo_latest", "financing_activity": "cff_latest"})

    bs_sorted = balancesheet.sort_values("year")
    bs_last2 = bs_sorted.groupby("company_id", as_index=False).tail(2)

    def _borrowings_declining(g: pd.DataFrame) -> bool:
        if len(g) < 2:
            return False
        g = g.sort_values("year")
        return bool(g["borrowings"].iloc[-1] < g["borrowings"].iloc[-2])

    declining = bs_last2.groupby("company_id").apply(_borrowings_declining, include_groups=False)
    declining = declining.rename("borrowings_declining_yoy").reset_index()

    out = cf_latest[["company_id", "cfo_latest", "cff_latest"]].merge(declining, on="company_id", how="left")
    out["distress_flag"] = (out["cfo_latest"] < 0) & (out["cff_latest"] > 0)
    out["deleveraging_flag"] = (out["cff_latest"] < 0) & (out["borrowings_declining_yoy"].fillna(False))
    return out.set_index("company_id")


def latest_real_pattern(capital_alloc: pd.DataFrame) -> pd.Series:
    """
    Latest capital-allocation pattern per company, EXCLUDING 'No Data'
    rows (company-years with no actual cashflow-statement row — see
    the cashflow_kpis._sign() bug-fix docstring). Falling back to the
    raw latest row would show 'No Data' as the headline pattern for
    the large majority of companies, which is technically accurate
    but useless as a displayed summary; analysts want the latest
    period that was actually reported.
    """
    real = capital_alloc[capital_alloc["pattern_label"] != "No Data"]
    latest = real.sort_values("year").groupby("company_id", as_index=False).tail(1)
    return latest.set_index("company_id")["pattern_label"]


def build_cashflow_intelligence(conn: sqlite3.Connection) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build cashflow intelligence."""
    ratios, cashflow, balancesheet, profitandloss, sectors, companies, capital_alloc = load_inputs(conn)

    verify_capital_allocation_coverage(capital_alloc, companies)
    dist = latest_pattern_distribution(capital_alloc)
    logger.info("Latest-year capital allocation pattern distribution:\n%s", dist.to_string())

    # "latest-complete" convention (see peer.py / dashboard/utils/db.py,
    # and tearsheet.py's load_company_bundle) — excludes interim
    # BS-only periods with no real P&L-derived data from being picked
    # as a company's "latest" row.
    ratios_latest = ratios.dropna(subset=["free_cash_flow_cr"]).sort_values("year").groupby("company_id", as_index=False).tail(1).set_index("company_id")
    fcf_cagr = compute_fcf_cagr_5yr(ratios)
    flags = compute_distress_and_deleveraging(cashflow, balancesheet)

    latest_pattern = latest_real_pattern(capital_alloc)

    pl_latest = profitandloss.sort_values("year").groupby("company_id", as_index=False).tail(1).set_index("company_id")

    df = companies.set_index("company_id").join(sectors.set_index("company_id"), how="left")
    df = df.join(ratios_latest[["cfo_quality_score", "cfo_quality_label", "capex_intensity_pct",
                                 "capex_intensity_label", "fcf_conversion_pct"]], how="left")
    df = df.join(fcf_cagr, how="left")
    df = df.join(flags[["distress_flag", "deleveraging_flag"]], how="left")
    df = df.join(latest_pattern.rename("capital_allocation_label"), how="left")

    df["distress_flag"] = df["distress_flag"].fillna(False)
    df["deleveraging_flag"] = df["deleveraging_flag"].fillna(False)
    df = df.rename(columns={"capex_intensity_label": "capex_label"})
    df = df.reset_index().rename(columns={"index": "company_id", "broad_sector": "sector"})

    final_cols = [
        "company_id", "sector", "cfo_quality_score", "cfo_quality_label", "capex_intensity_pct",
        "capex_label", "fcf_cagr_5yr", "fcf_conversion_pct", "distress_flag", "deleveraging_flag",
        "capital_allocation_label",
    ]
    df = df[final_cols].sort_values("company_id").reset_index(drop=True)

    # Distress alerts CSV — CFO, CFF, latest net profit for flagged companies
    cf_latest = cashflow.sort_values("year").groupby("company_id", as_index=False).tail(1)
    cf_latest = cf_latest.set_index("company_id")[["operating_activity", "financing_activity"]]
    distressed_ids = df.loc[df["distress_flag"], "company_id"]
    alerts = companies.set_index("company_id").loc[distressed_ids, ["company_name"]].join(cf_latest)
    alerts = alerts.join(pl_latest[["net_profit"]])
    alerts = alerts.rename(columns={
        "operating_activity": "cfo_latest_cr", "financing_activity": "cff_latest_cr", "net_profit": "latest_net_profit_cr",
    }).reset_index().rename(columns={"index": "company_id"})

    return df, alerts


def compute_pattern_changes(capital_alloc: pd.DataFrame) -> pd.DataFrame:
    """
    Pure computation for Day 32's pattern-change report: every
    year-over-year capital-allocation pattern change. 'No Data'
    periods (see cashflow_kpis._sign() bug fix) are excluded from the
    comparison sequence first — a transition into or out of a period
    with no actual cashflow statement is a reporting gap, not a real
    change in company behaviour, and would otherwise inflate the
    change count with noise (85 of 566 raw transitions were exactly
    this before the fix).
    """
    real = capital_alloc[capital_alloc["pattern_label"] != "No Data"]
    rows = []
    for company_id, g in real.sort_values("year").groupby("company_id"):
        years = g["year"].tolist()
        patterns = g["pattern_label"].tolist()
        for i in range(1, len(years)):
            if patterns[i] != patterns[i - 1]:
                rows.append({
                    "company_id": company_id,
                    "from_year": years[i - 1],
                    "to_year": years[i],
                    "from_pattern": patterns[i - 1],
                    "to_pattern": patterns[i],
                })
    return pd.DataFrame(rows, columns=["company_id", "from_year", "to_year", "from_pattern", "to_pattern"])


def write_pattern_changes(capital_alloc: pd.DataFrame) -> pd.DataFrame:
    """Day 32: computes and writes output/pattern_changes.csv. See compute_pattern_changes()."""
    changes = compute_pattern_changes(capital_alloc)
    path = OUTPUT_DIR / "pattern_changes.csv"
    changes.to_csv(path, index=False)
    logger.info("Wrote %s (%d pattern changes across the universe)", path, len(changes))
    return changes


def main():
    """Main."""
    conn = sqlite3.connect(DB_PATH)
    try:
        df, alerts = build_cashflow_intelligence(conn)
        capital_alloc = pd.read_csv(OUTPUT_DIR / "capital_allocation.csv")
        write_pattern_changes(capital_alloc)
    finally:
        conn.close()

    intel_path = OUTPUT_DIR / "cashflow_intelligence.xlsx"
    df.to_excel(intel_path, index=False, sheet_name="Cash Flow Intelligence")
    logger.info("Wrote %s (%d rows, %d columns)", intel_path, len(df), len(df.columns))
    if len(df) == 92:
        logger.info("EXIT CRITERION MET: cashflow_intelligence.xlsx has 92 rows.")
    else:
        logger.error("EXIT CRITERION FAILED: expected 92 rows, got %d", len(df))

    alerts_path = OUTPUT_DIR / "distress_alerts.csv"
    alerts.to_csv(alerts_path, index=False)
    logger.info("Wrote %s (%d companies flagged for distress)", alerts_path, len(alerts))


if __name__ == "__main__":
    main()
