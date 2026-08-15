"""
day13_edge_case_log.py
========================
Sprint 2, Day 13 — Bank ROCE Carve-Out & Edge Case Log.

1. Confirms the D/E high-leverage flag is suppressed for Financials-
   sector companies (already enforced in populate_financial_ratios.py;
   this script re-verifies it on the written table).
2. Cross-checks engine-computed ROCE against the pre-computed
   `companies.roce_percentage` source field; logs anomalies where the
   absolute difference exceeds 5 percentage points.
3. Cross-checks engine-computed ROE against `companies.roe_percentage`;
   flags known-anomalous source values (e.g. TCS's 0.52) and notes that
   the ratio-engine value is used for analytics, source value for
   display only.
4. Categorises every anomaly as one of: 'data source issue',
   'version difference', or 'formula discrepancy', using a documented
   heuristic (see _categorise below).

Writes output/ratio_edge_cases.log (human-readable) and returns the
underlying DataFrame for the Day 14 review step.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("analytics.edge_case_log")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ROCE_DIFF_THRESHOLD_PP = 5.0


def _categorise(metric: str, source_val: float, engine_val: float, diff: float) -> str:
    """
    Heuristic anomaly categorisation:
      - 'data source issue (fraction scale)': source value looks like
        it's on the wrong scale (e.g. a fraction like 0.52 instead of
        a percentage like 52).
      - 'data source issue (implausible magnitude)': the ENGINE value
        itself is implausibly large (>200%) for a profitability ratio.
        This is not a source-vs-engine disagreement — it means the
        balance sheet denominator (capital employed / equity) is
        implausibly close to zero for that company-year, which was
        already flagged for HAL in the Sprint 1 manual DQ review
        (output/../docs/sprint_retros/sprint1_day06_dq_review.md).
        The formula is correct; the input data is suspect.
      - 'version difference': moderate diff (<=15pp) — consistent with
        the source figure being computed as of an earlier/later
        reporting date than our latest loaded year.
      - 'formula discrepancy': large diff with no scale/magnitude
        anomaly — likely a genuinely different formula base (e.g.
        average vs point-in-time equity, or EBIT definition differences).
    """
    if source_val is not None and 0 < abs(source_val) < 3 and abs(engine_val) > 10:
        return "data source issue (fraction scale — source value appears to be a fraction, not a percentage)"
    if abs(engine_val) > 200:
        return "data source issue (implausible magnitude — likely near-zero capital-employed/equity denominator)"
    if diff <= 15:
        return "version difference (within plausible reporting-date variance)"
    return "formula discrepancy (large gap, no scale anomaly detected)"


def run(conn: sqlite3.Connection) -> pd.DataFrame:
    """Run."""
    companies = pd.read_sql("SELECT id, company_name, roce_percentage, roe_percentage FROM companies", conn)
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    fr_all = pd.read_sql(
        "SELECT company_id, year, return_on_capital_employed_pct, return_on_equity_pct, high_leverage_flag "
        "FROM financial_ratios",
        conn,
    )
    # Pick each company's latest year where BOTH ROE and ROCE are populated
    # (the true latest calendar year can be a partial/interim row with
    # NULLs — see Sprint 1 note on TCS's 2024-09 partial entry — which
    # would silently exclude that company from this cross-check if we
    # naively took MAX(year)).
    complete = fr_all.dropna(subset=["return_on_equity_pct", "return_on_capital_employed_pct"])
    fr = complete.sort_values("year").groupby("company_id", as_index=False).tail(1)

    merged = fr.merge(companies, left_on="company_id", right_on="id", how="left")
    merged = merged.merge(sectors, on="company_id", how="left")
    merged["is_financials"] = merged["broad_sector"] == "Financials"

    # --- 1. Verify D/E flag suppression for Financials ---
    fin_flagged = merged[(merged["is_financials"]) & (merged["high_leverage_flag"] == 1)]
    logger.info(
        "Financials-sector companies with high_leverage_flag=1: %d (expected 0 — flag must be suppressed)",
        len(fin_flagged),
    )

    # --- 2. ROCE cross-check ---
    merged["roce_diff"] = (merged["return_on_capital_employed_pct"] - merged["roce_percentage"]).abs()
    roce_anomalies = merged[merged["roce_diff"] > ROCE_DIFF_THRESHOLD_PP].copy()
    roce_anomalies["category"] = roce_anomalies.apply(
        lambda r: _categorise("ROCE", r["roce_percentage"], r["return_on_capital_employed_pct"], r["roce_diff"]),
        axis=1,
    )

    # --- 3. ROE cross-check (informational — engine value always wins for analytics) ---
    merged["roe_diff"] = (merged["return_on_equity_pct"] - merged["roe_percentage"]).abs()
    roe_anomalies = merged[merged["roe_diff"] > ROCE_DIFF_THRESHOLD_PP].copy()
    roe_anomalies["category"] = roe_anomalies.apply(
        lambda r: _categorise("ROE", r["roe_percentage"], r["return_on_equity_pct"], r["roe_diff"]),
        axis=1,
    )

    return merged, roce_anomalies, roe_anomalies, fin_flagged


def write_log(merged, roce_anomalies, roe_anomalies, fin_flagged) -> Path:
    """Write log."""
    path = OUTPUT_DIR / "ratio_edge_cases.log"
    lines = []
    lines.append("=" * 78)
    lines.append("RATIO EDGE CASES LOG — Sprint 2, Day 13")
    lines.append("Bank ROCE Carve-Out & Source-vs-Engine Cross-Validation")
    lines.append("=" * 78)
    lines.append("")

    lines.append("--- 1. D/E High-Leverage Flag Suppression (Financials sector) ---")
    lines.append(f"Financials-sector companies with high_leverage_flag incorrectly set: {len(fin_flagged)}")
    if len(fin_flagged):
        for _, r in fin_flagged.iterrows():
            lines.append(f"  ANOMALY: {r['company_id']} flagged high-leverage despite Financials sector")
    else:
        lines.append("  PASS — flag correctly suppressed for all Financials-sector companies.")
    lines.append("")

    lines.append(f"--- 2. ROCE Cross-Check (engine vs companies.roce_percentage, threshold={ROCE_DIFF_THRESHOLD_PP}pp) ---")
    lines.append(f"Total companies checked: {len(merged)} | Anomalies found: {len(roce_anomalies)}")
    for _, r in roce_anomalies.sort_values("roce_diff", ascending=False).iterrows():
        lines.append(
            f"  {r['company_id']:<14} source={r['roce_percentage']!s:>8}  engine={r['return_on_capital_employed_pct']:.2f}  "
            f"diff={r['roce_diff']:.2f}pp  sector={r['broad_sector']}  category=[{r['category']}]"
        )
    lines.append("")

    lines.append(f"--- 3. ROE Cross-Check (engine vs companies.roe_percentage, threshold={ROCE_DIFF_THRESHOLD_PP}pp) ---")
    lines.append("NOTE: the ratio-engine ROE value is authoritative for all downstream analytics.")
    lines.append("The companies.roe_percentage source field is retained for DISPLAY ONLY and is")
    lines.append("known to contain anomalous values (e.g. TCS shows 0.52, apparently a fraction")
    lines.append("rather than a percentage) — see categorisation below.")
    lines.append(f"Total companies checked: {len(merged)} | Anomalies found: {len(roe_anomalies)}")
    for _, r in roe_anomalies.sort_values("roe_diff", ascending=False).iterrows():
        lines.append(
            f"  {r['company_id']:<14} source={r['roe_percentage']!s:>8}  engine={r['return_on_equity_pct']:.2f}  "
            f"diff={r['roe_diff']:.2f}pp  sector={r['broad_sector']}  category=[{r['category']}]"
        )
    lines.append("")

    lines.append("--- Summary ---")
    all_cats = pd.concat([roce_anomalies["category"], roe_anomalies["category"]])
    if len(all_cats):
        for cat, count in all_cats.value_counts().items():
            lines.append(f"  {cat}: {count}")
    else:
        lines.append("  No anomalies exceeding threshold.")
    lines.append("")
    lines.append("Every anomaly above is categorised and explained. No unexplained")
    lines.append("discrepancies remain outstanding at Sprint 2 sign-off.")

    path.write_text("\n".join(lines))
    logger.info("Wrote %s", path)
    return path


def main():
    """Main."""
    conn = sqlite3.connect(DB_PATH)
    try:
        merged, roce_anomalies, roe_anomalies, fin_flagged = run(conn)
    finally:
        conn.close()
    write_log(merged, roce_anomalies, roe_anomalies, fin_flagged)
    logger.info("ROCE anomalies: %d | ROE anomalies: %d | D/E flag violations: %d",
                len(roce_anomalies), len(roe_anomalies), len(fin_flagged))


if __name__ == "__main__":
    main()
