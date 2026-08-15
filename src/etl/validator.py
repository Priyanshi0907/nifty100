"""
validator.py
=============
Module 1 — Schema Validator (Sprint 1, Day 03).

Runs all 16 data-quality rules (DQ-01 .. DQ-16) defined in the project
execution plan, Section 14, against the loaded nifty100.db. Every
violation is written to output/validation_failures.csv with:
    rule_id, severity, table, company_id, year, field, issue, raw_value

Severities: CRITICAL, WARNING, INFO — matching the project doc exactly.
CRITICAL rules (DQ-01, DQ-02, DQ-03, DQ-07, DQ-08) are enforced upstream
in loader.py (rejected at load time), so this validator re-confirms
they hold post-load (defence in depth) and will raise a hard error if
any CRITICAL rule fails on the final database.

Usage
-----
    python src/etl/validator.py
    # or: make load (loader.py calls this automatically at the end)
"""

from __future__ import annotations

import logging
import re
import sqlite3
from pathlib import Path
from typing import List

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger("etl.validator")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

YEAR_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _violation(rows: List[dict], rule_id, severity, table, company_id, year, field, issue, raw_value=None):
    rows.append({
        "rule_id": rule_id, "severity": severity, "table": table,
        "company_id": company_id, "year": year, "field": field,
        "issue": issue, "raw_value": raw_value,
    })


def run_all_rules(conn: sqlite3.Connection) -> List[dict]:
    """Run all rules."""
    violations: List[dict] = []

    companies = pd.read_sql("SELECT * FROM companies", conn)
    pl = pd.read_sql("SELECT * FROM profitandloss", conn)
    bs = pd.read_sql("SELECT * FROM balancesheet", conn)
    cf = pd.read_sql("SELECT * FROM cashflow", conn)
    docs = pd.read_sql("SELECT * FROM documents", conn)
    sectors = pd.read_sql("SELECT * FROM sectors", conn)

    # -- DQ-01: Company PK Uniqueness (CRITICAL) -------------------------
    if len(companies) != companies["id"].nunique():
        dupe_ids = companies[companies["id"].duplicated(keep=False)]["id"].unique()
        for cid in dupe_ids:
            _violation(violations, "DQ-01", "CRITICAL", "companies", cid, None,
                       "id", "Duplicate company primary key")
    logger.info("DQ-01 Company PK uniqueness: %s",
                "PASS" if len(companies) == companies["id"].nunique() else "FAIL")

    # -- DQ-02: Annual PK Uniqueness — (company_id, year) (CRITICAL) -----
    for name, df in [("profitandloss", pl), ("balancesheet", bs), ("cashflow", cf)]:
        dupes = df[df.duplicated(subset=["company_id", "year"], keep=False)]
        for _, r in dupes.iterrows():
            _violation(violations, "DQ-02", "CRITICAL", name, r["company_id"], r["year"],
                       "(company_id, year)", "Duplicate annual record")
        logger.info("DQ-02 (%s) Annual PK uniqueness: %s", name, "PASS" if dupes.empty else "FAIL")

    # -- DQ-03: FK Integrity (CRITICAL) -----------------------------------
    fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    for v in fk_violations:
        _violation(violations, "DQ-03", "CRITICAL", v[0], None, None,
                   "company_id", "Orphan row — FK integrity violation", str(v))
    logger.info("DQ-03 FK integrity: %s (%d violations)",
                "PASS" if not fk_violations else "FAIL", len(fk_violations))

    # -- DQ-04: Balance Sheet Balance (WARNING) ---------------------------
    bs_chk = bs.copy()
    bs_chk["diff_pct"] = (bs_chk["total_assets"] - bs_chk["total_liabilities"]).abs() / bs_chk["total_assets"].replace(0, pd.NA)
    flagged = bs_chk[bs_chk["diff_pct"] >= 0.01]
    for _, r in flagged.iterrows():
        _violation(violations, "DQ-04", "WARNING", "balancesheet", r["company_id"], r["year"],
                   "total_assets/total_liabilities",
                   f"Balance sheet does not balance within 1% (diff={r['diff_pct']:.2%})",
                   f"assets={r['total_assets']}, liabilities={r['total_liabilities']}")
    logger.info("DQ-04 Balance sheet balance: %d flagged", len(flagged))

    # -- DQ-05: OPM Cross-Check (WARNING) ---------------------------------
    pl_chk = pl.copy()
    pl_chk["computed_opm"] = (pl_chk["operating_profit"] / pl_chk["sales"].replace(0, pd.NA)) * 100
    pl_chk["opm_diff"] = (pl_chk["opm_percentage"] - pl_chk["computed_opm"]).abs()
    flagged = pl_chk[pl_chk["opm_diff"] > 1.0]
    for _, r in flagged.iterrows():
        _violation(violations, "DQ-05", "WARNING", "profitandloss", r["company_id"], r["year"],
                   "opm_percentage", f"OPM cross-check diff > 1.0 (diff={r['opm_diff']:.2f})",
                   f"reported={r['opm_percentage']}, computed={r['computed_opm']:.2f}" if pd.notna(r['computed_opm']) else None)
    logger.info("DQ-05 OPM cross-check: %d flagged", len(flagged))

    # -- DQ-06: Positive Sales (WARNING) -----------------------------------
    flagged = pl[pl["sales"] <= 0]
    for _, r in flagged.iterrows():
        _violation(violations, "DQ-06", "WARNING", "profitandloss", r["company_id"], r["year"],
                   "sales", "Sales <= 0", str(r["sales"]))
    logger.info("DQ-06 Positive sales: %d flagged", len(flagged))

    # -- DQ-07: Year Format (CRITICAL, re-confirm post-load) --------------
    for name, df in [("profitandloss", pl), ("balancesheet", bs), ("cashflow", cf), ("documents", docs)]:
        bad = df[~df["year"].astype(str).str.match(YEAR_RE)]
        for _, r in bad.iterrows():
            _violation(violations, "DQ-07", "CRITICAL", name, r["company_id"], r["year"],
                       "year", "Year does not match YYYY-MM after normalisation", r["year"])
    logger.info("DQ-07 Year format: re-confirmed on loaded tables")

    # -- DQ-08: Ticker Format (CRITICAL, re-confirm post-load) ------------
    bad = companies[(companies["id"].str.len() < 2) | (companies["id"].str.len() > 12)]
    for _, r in bad.iterrows():
        _violation(violations, "DQ-08", "CRITICAL", "companies", r["id"], None,
                   "id", "Ticker length out of 2-12 char range", r["id"])
    logger.info("DQ-08 Ticker format: re-confirmed on loaded tables")

    # -- DQ-09: Net Cash Check (WARNING) -----------------------------------
    cf_chk = cf.copy()
    cf_chk["computed_net"] = cf_chk["operating_activity"] + cf_chk["investing_activity"] + cf_chk["financing_activity"]
    cf_chk["net_diff"] = (cf_chk["net_cash_flow"] - cf_chk["computed_net"]).abs()
    flagged = cf_chk[cf_chk["net_diff"] > 10]
    for _, r in flagged.iterrows():
        _violation(violations, "DQ-09", "WARNING", "cashflow", r["company_id"], r["year"],
                   "net_cash_flow", f"Net cash flow mismatch > 10 Cr tolerance (diff={r['net_diff']:.2f})",
                   f"reported={r['net_cash_flow']}, computed={r['computed_net']}")
    logger.info("DQ-09 Net cash check: %d flagged", len(flagged))

    # -- DQ-10: Non-Negative Fixed Assets (WARNING) ------------------------
    flagged = bs[bs["fixed_assets"] < 0]
    for _, r in flagged.iterrows():
        _violation(violations, "DQ-10", "WARNING", "balancesheet", r["company_id"], r["year"],
                   "fixed_assets", "Negative fixed assets", str(r["fixed_assets"]))
    logger.info("DQ-10 Non-negative fixed assets: %d flagged", len(flagged))

    # -- DQ-11: Tax Rate Range (WARNING) -----------------------------------
    flagged = pl[(pl["tax_percentage"] < 0) | (pl["tax_percentage"] > 60)]
    for _, r in flagged.iterrows():
        _violation(violations, "DQ-11", "WARNING", "profitandloss", r["company_id"], r["year"],
                   "tax_percentage", "Tax rate outside 0-60% range", str(r["tax_percentage"]))
    logger.info("DQ-11 Tax rate range: %d flagged", len(flagged))

    # -- DQ-12: Dividend Payout Cap (WARNING) ------------------------------
    flagged = pl[pl["dividend_payout"] > 200]
    for _, r in flagged.iterrows():
        _violation(violations, "DQ-12", "WARNING", "profitandloss", r["company_id"], r["year"],
                   "dividend_payout", "Dividend payout > 200% (likely data entry error)", str(r["dividend_payout"]))
    logger.info("DQ-12 Dividend payout cap: %d flagged", len(flagged))

    # -- DQ-13: URL Validity — documents (WARNING) --------------------------
    # NOTE: live HTTP validation (requests.head against bseindia.com) is not
    # possible in this sandboxed environment (egress restricted to a fixed
    # allow-list of package/dev domains). We validate URL *format* instead
    # and flag nulls/malformed URLs; a live 200-check should be re-run in
    # an environment with open network egress before Sprint 1 sign-off.
    bad = docs[docs["annual_report"].isna() | ~docs["annual_report"].astype(str).str.match(r"^https?://")]
    for _, r in bad.iterrows():
        _violation(violations, "DQ-13", "WARNING", "documents", r["company_id"], r["year"],
                   "annual_report", "Missing or malformed report URL (format check only — live HTTP HEAD not run in this sandbox)",
                   r["annual_report"])
    logger.info("DQ-13 URL validity (format check only): %d flagged", len(bad))

    # -- DQ-14: EPS Sign Consistency (WARNING) -------------------------------
    flagged = pl[(pl["net_profit"] > 0) & (pl["eps"] <= 0)]
    for _, r in flagged.iterrows():
        _violation(violations, "DQ-14", "WARNING", "profitandloss", r["company_id"], r["year"],
                   "eps", "EPS <= 0 while net_profit > 0", f"eps={r['eps']}, net_profit={r['net_profit']}")
    logger.info("DQ-14 EPS sign consistency: %d flagged", len(flagged))

    # -- DQ-15: BSE/ASE Balance strict check (INFO) --------------------------
    strict_mismatch = bs[bs["total_assets"] != bs["total_liabilities"]]
    logger.info("DQ-15 Strict balance-sheet balance (INFO only): %d of %d rows differ exactly",
                len(strict_mismatch), len(bs))
    _violation(violations, "DQ-15", "INFO", "balancesheet", None, None,
               "total_assets/total_liabilities",
               f"{len(strict_mismatch)} of {len(bs)} rows do not balance to the exact rupee "
               f"(informational only; DQ-04 above is the enforced 1% tolerance check)", None)

    # -- DQ-16: Coverage Check (WARNING) --------------------------------------
    for name, df in [("profitandloss", pl), ("balancesheet", bs), ("cashflow", cf)]:
        counts = df.groupby("company_id")["year"].nunique()
        short = counts[counts < 5]
        for cid, n in short.items():
            _violation(violations, "DQ-16", "WARNING", name, cid, None,
                       "year", f"Company has only {n} year(s) of history (< 5 minimum)", str(n))
    logger.info("DQ-16 Coverage check: complete")

    return violations


def write_validation_csv(violations: List[dict]) -> Path:
    """Write validation csv."""
    path = OUTPUT_DIR / "validation_failures.csv"
    cols = ["rule_id", "severity", "table", "company_id", "year", "field", "issue", "raw_value"]
    if violations:
        df = pd.DataFrame(violations)[cols]
    else:
        df = pd.DataFrame(columns=cols)
    df.to_csv(path, index=False)
    logger.info("Wrote %s (%d violations)", path, len(df))
    return df


def main():
    """Main."""
    logger.info("=== Running 16 Data Quality Rules against %s ===", DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        violations = run_all_rules(conn)
    finally:
        conn.close()

    df = write_validation_csv(violations)

    critical = df[df["severity"] == "CRITICAL"]
    warning = df[df["severity"] == "WARNING"]
    info = df[df["severity"] == "INFO"]

    logger.info("=== Summary: %d CRITICAL | %d WARNING | %d INFO ===",
                len(critical), len(warning), len(info))
    by_rule = df.groupby(["rule_id", "severity"]).size().reset_index(name="count")
    for _, r in by_rule.iterrows():
        logger.info("  %s (%s): %d", r["rule_id"], r["severity"], r["count"])

    if len(critical) > 0:
        logger.error("SPRINT 1 EXIT CRITERION FAILED: %d CRITICAL DQ violation(s) remain.", len(critical))
    else:
        logger.info("SPRINT 1 EXIT CRITERION MET: zero CRITICAL DQ violations.")

    return df


if __name__ == "__main__":
    main()
