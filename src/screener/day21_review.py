"""
day21_review.py
=================
Sprint 3, Day 21 — Tests & Sprint Review verification script.

Runs the checks the spec explicitly asks for and writes a
human-readable review log to output/sprint3_day21_review.log:

  1. Each of the 6 presets returns between 5 and 50 companies.
  2. Quality Compounder top-5 results manually verified against
     ROE > 15% and D/E < 1 (or Financials-sector skip).
  3. Peer ranking spot-check: within IT Services and FMCG, the company
     with the highest ROE has the highest ROE percentile rank.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import load_config, run_all_presets  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def check_preset_counts(results: dict, config: dict) -> list:
    """Check preset counts."""
    lines = ["--- 1. Preset company-count check (target: 5-50) ---"]
    all_pass = True
    for key, df in results.items():
        n = len(df)
        ok = 5 <= n <= 50
        all_pass = all_pass and ok
        status = "PASS" if ok else "FAIL"
        lines.append(f"  {config['presets'][key]['display_name']:<22} {n:>3} companies -> {status}")
    if not all_pass:
        lines.append("")
        lines.append("  See docs/sprint_retros/sprint3_retro.md for details on any threshold")
        lines.append("  adjustments made to bring presets within the target range.")
    return lines


def check_quality_compounder_top5(results: dict) -> list:
    """Check quality compounder top5."""
    lines = ["", "--- 2. Quality Compounder top-5 manual verification (ROE>15%, D/E<1) ---"]
    df = results["quality_compounder"].head(5)
    for _, row in df.iterrows():
        roe = row["return_on_equity_pct"]
        de = row["debt_to_equity"]
        is_fin = row.get("broad_sector") == "Financials"
        roe_ok = roe is not None and roe > 15
        de_ok = is_fin or (de is not None and de < 1)
        status = "PASS" if (roe_ok and de_ok) else "FAIL"
        lines.append(
            f"  {row['company_id']:<12} ROE={roe:.2f}%  D/E={de if de is not None else 'N/A'}  "
            f"sector={row.get('broad_sector')}  -> {status}"
        )
    return lines


def check_peer_ranking_monotonic(conn: sqlite3.Connection, group_name: str) -> list:
    """Check peer ranking monotonic."""
    lines = ["", f"--- 3. Peer ranking spot-check: {group_name} (highest ROE = highest percentile) ---"]
    df = pd.read_sql(
        "SELECT company_id, value, percentile_rank FROM peer_percentiles "
        "WHERE peer_group_name = ? AND metric = 'return_on_equity_pct' ORDER BY value DESC",
        conn, params=(group_name,),
    )
    if df.empty:
        lines.append(f"  No data for {group_name}")
        return lines
    top_company = df.iloc[0]
    max_percentile_company = df.loc[df["percentile_rank"].idxmax()]
    ok = top_company["company_id"] == max_percentile_company["company_id"]
    lines.append(f"  Highest ROE: {top_company['company_id']} ({top_company['value']:.2f}%)")
    lines.append(f"  Highest percentile: {max_percentile_company['company_id']} ({max_percentile_company['percentile_rank']:.2f})")
    lines.append(f"  -> {'PASS' if ok else 'FAIL'}")
    for _, row in df.iterrows():
        lines.append(f"    {row['company_id']:<12} ROE={row['value']:.2f}%  percentile={row['percentile_rank']:.2f}")
    return lines


def main():
    """Main."""
    config = load_config()
    results = run_all_presets()
    conn = sqlite3.connect(DB_PATH)

    lines = ["=" * 78, "SPRINT 3 — DAY 21 REVIEW LOG", "=" * 78]
    lines += check_preset_counts(results, config)
    lines += check_quality_compounder_top5(results)
    lines += check_peer_ranking_monotonic(conn, "IT Services")
    lines += check_peer_ranking_monotonic(conn, "FMCG")

    conn.close()

    path = OUTPUT_DIR / "sprint3_day21_review.log"
    path.write_text("\n".join(lines))
    print("\n".join(lines))
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
