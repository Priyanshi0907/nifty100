r"""
parser.py
=========
Sprint 5, Day 29 — NLP: Analysis Text Parser.

Parses the free-text period/percentage fields in the `analysis` table
(loaded from analysis.xlsx in Sprint 1: compounded_sales_growth,
compounded_profit_growth, stock_price_cagr, roe) into structured
(period_years, value_pct) rows.

SOURCE DATA NOTE: analysis.xlsx only has 20 raw records (16 loaded,
4 rejected — see output/load_audit.csv), covering 4 companies
(HDFCBANK, INFY, SBILIFE, TCS), 4 period-rows each. This module
parses whatever text exists for those 4 companies; it is a genuine
source-data limitation, not a parser bug — the other 88 companies
simply have no analysis.xlsx text to parse.

REGEX NOTE: the spec's suggested pattern, r"(\d+)\s*Years?:?\s*([\d.]+)%",
only matches "N Years: X%"-shaped text. The actual data also contains
"TTM: X%", "1 Year: X%", "Last Year: X%", inconsistent/missing colons,
irregular internal whitespace, and negative percentages (e.g.
"1 Year:         -2%"). We extend the pattern to a period-alias map
covering all four period spellings found in the source data, and
allow an optional leading minus sign on the value — otherwise every
TTM/1-Year/Last-Year row (a quarter of the whole dataset) and every
negative reading would incorrectly land in parse_failures.

OUTPUT FILENAME NOTE: the spec names the failure log
"output/parse_failures.csv" — but that exact filename is already a
Sprint 1 Day 02 deliverable (ETL row-rejection log; see
src/etl/loader.py). Overwriting it here would destroy a signed-off
Sprint 1 artifact and silently rename its columns. We do not reuse
that name; NLP parse failures are written to the clearly-scoped
output/nlp_parse_failures.csv instead. This is called out here, in
the Sprint 5 retro, and in README.md, following the same
transparent-deviation pattern used for prior spec inconsistencies
(see cashflow_kpis.py, tests/dq/test_dq_regression.py).

Usage
-----
    python src/nlp/parser.py
"""

from __future__ import annotations

import logging
import re
import sqlite3
from pathlib import Path
from typing import List, Optional, Tuple

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("nlp.parser")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Field name -> external metric_type label used in the output CSV.
FIELD_TO_METRIC = {
    "compounded_sales_growth": "compounded_sales_growth",
    "compounded_profit_growth": "compounded_profit_growth",
    "stock_price_cagr": "stock_price_cagr",
    "roe": "roe",
}

# Period aliases seen in the raw text -> numeric period_years.
# TTM / "1 Year" / "Last Year" are all treated as a trailing 1-year
# reading (documented assumption — see module docstring).
_PERIOD_ALIASES = {
    "years": None,   # numeric prefix supplies the value, e.g. "10 Years"
    "year": None,    # e.g. "1 Year"
    "ttm": 1,
    "last year": 1,
}

# Matches "<N> Year(s)" (numeric period) OR one of the fixed aliases
# (TTM / Last Year), followed by an optional colon, arbitrary
# whitespace, and a signed percentage value.
_RE_NUMERIC_PERIOD = re.compile(
    r"^\s*(\d+)\s*Years?\s*:?\s*(-?[\d.]+)\s*%\s*$", re.IGNORECASE
)
_RE_ALIAS_PERIOD = re.compile(
    r"^\s*(TTM|Last\s+Year|1\s*Year)\s*:?\s*(-?[\d.]+)\s*%\s*$", re.IGNORECASE
)


def parse_period_value(raw_text: Optional[str]) -> Tuple[Optional[int], Optional[float], Optional[str]]:
    """
    Parse a single raw text cell (e.g. "10 Years: 21%", "TTM:  47%",
    "Last Year:    17%") into (period_years, value_pct, error_reason).

    On success: (int, float, None).
    On failure: (None, None, "PARSE_ERROR") — raw_text does not match
    any recognised period/percentage shape.
    """
    if raw_text is None or not str(raw_text).strip():
        return None, None, "EMPTY_VALUE"

    text = str(raw_text).strip()

    m = _RE_NUMERIC_PERIOD.match(text)
    if m:
        return int(m.group(1)), float(m.group(2)), None

    m = _RE_ALIAS_PERIOD.match(text)
    if m:
        alias = m.group(1).lower().replace("  ", " ")
        alias = " ".join(alias.split())  # collapse internal whitespace
        period = 1  # TTM / "1 Year" / "Last Year" all -> trailing 1yr
        return period, float(m.group(2)), None

    return None, None, "PARSE_ERROR"


def parse_analysis_table(conn: sqlite3.Connection) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Reads every row of the `analysis` table and parses each of the 4
    text fields. Returns (parsed_df, failures_df).

    parsed_df columns:   company_id, metric_type, period_years, value_pct
    failures_df columns: company_id, field, raw_value, reason
    """
    df = pd.read_sql("SELECT * FROM analysis", conn)

    parsed_rows: List[dict] = []
    failure_rows: List[dict] = []

    for _, row in df.iterrows():
        company_id = row["company_id"]
        for field, metric_type in FIELD_TO_METRIC.items():
            raw_value = row.get(field)
            period, value, reason = parse_period_value(raw_value)
            if reason is None:
                parsed_rows.append({
                    "company_id": company_id,
                    "metric_type": metric_type,
                    "period_years": period,
                    "value_pct": value,
                })
            else:
                failure_rows.append({
                    "company_id": company_id,
                    "field": field,
                    "raw_value": raw_value,
                    "reason": reason,
                })

    parsed_df = pd.DataFrame(parsed_rows, columns=["company_id", "metric_type", "period_years", "value_pct"])
    failures_df = pd.DataFrame(failure_rows, columns=["company_id", "field", "raw_value", "reason"])
    return parsed_df, failures_df


# ---------------------------------------------------------------------
# Cross-validation against the Ratio Engine (Sprint 2)
# ---------------------------------------------------------------------

_ENGINE_CAGR_COLUMN = {
    "compounded_sales_growth": "revenue_cagr_{p}yr",
    "compounded_profit_growth": "pat_cagr_{p}yr",
}


def _latest_stock_price_cagr(conn: sqlite3.Connection, company_id: str, period_years: int) -> Optional[float]:
    """
    Computes an actual trailing stock-price CAGR from stock_prices as
    the ground truth to check stock_price_cagr text against (the
    Ratio Engine has no stored price-CAGR field to compare to).
    Uses the latest available adjusted_close and the adjusted_close
    closest to (latest_date - period_years) years earlier.
    """
    prices = pd.read_sql(
        "SELECT date, adjusted_close FROM stock_prices WHERE company_id = ? ORDER BY date",
        conn, params=(company_id,),
    )
    if prices.empty:
        return None
    prices["date"] = pd.to_datetime(prices["date"])
    end_row = prices.iloc[-1]
    end_date, end_price = end_row["date"], end_row["adjusted_close"]
    target_date = end_date - pd.DateOffset(years=period_years)
    prior = prices[prices["date"] <= target_date]
    if prior.empty or end_price is None or pd.isna(end_price):
        return None
    start_price = prior.iloc[-1]["adjusted_close"]
    if start_price is None or pd.isna(start_price) or start_price <= 0:
        return None
    years = (end_date - prior.iloc[-1]["date"]).days / 365.25
    if years < 0.5:
        return None
    return ((end_price / start_price) ** (1 / years) - 1) * 100


def cross_validate(conn: sqlite3.Connection, parsed_df: pd.DataFrame, divergence_threshold: float = 5.0) -> pd.DataFrame:
    """
    Cross-checks parsed CAGR-shaped values against the Ratio Engine
    (or, for stock_price_cagr, against a directly computed
    trailing-price CAGR). Flags any |parsed - computed| > threshold
    percentage points for manual review.

    Returns a DataFrame with one row per (company, metric, period)
    that had a comparable engine/computed value, including a
    `divergence_flag` boolean column.
    """
    fr = pd.read_sql(
        "SELECT company_id, year, revenue_cagr_3yr, revenue_cagr_5yr, revenue_cagr_10yr, "
        "pat_cagr_3yr, pat_cagr_5yr, pat_cagr_10yr, return_on_equity_pct FROM financial_ratios",
        conn,
    )
    latest_fr = fr.sort_values("year").groupby("company_id", as_index=False).tail(1).set_index("company_id")

    rows = []
    for _, r in parsed_df.iterrows():
        company_id, metric, period, parsed_value = r["company_id"], r["metric_type"], r["period_years"], r["value_pct"]
        computed_value = None
        basis = None

        if metric in _ENGINE_CAGR_COLUMN and period in (3, 5, 10):
            col = _ENGINE_CAGR_COLUMN[metric].format(p=period)
            if company_id in latest_fr.index and col in latest_fr.columns:
                val = latest_fr.loc[company_id, col]
                computed_value = None if pd.isna(val) else float(val)
                basis = f"financial_ratios.{col} (latest year)"
        elif metric == "roe" and period == 1:
            # Compare TTM/Last-Year ROE text against the latest computed ROE.
            if company_id in latest_fr.index:
                val = latest_fr.loc[company_id, "return_on_equity_pct"]
                computed_value = None if pd.isna(val) else float(val)
                basis = "financial_ratios.return_on_equity_pct (latest year)"
        elif metric == "stock_price_cagr" and period:
            computed_value = _latest_stock_price_cagr(conn, company_id, period)
            basis = f"stock_prices trailing {period}yr CAGR (computed)"

        if computed_value is None:
            continue

        diff = abs(parsed_value - computed_value)
        rows.append({
            "company_id": company_id,
            "metric_type": metric,
            "period_years": period,
            "parsed_value_pct": parsed_value,
            "computed_value_pct": round(computed_value, 4),
            "diff_pp": round(diff, 4),
            "basis": basis,
            "divergence_flag": diff > divergence_threshold,
        })

    return pd.DataFrame(rows)


def main():
    """Main."""
    conn = sqlite3.connect(DB_PATH)
    try:
        parsed_df, failures_df = parse_analysis_table(conn)

        parsed_path = OUTPUT_DIR / "analysis_parsed.csv"
        parsed_df.to_csv(parsed_path, index=False)
        logger.info("Wrote %s (%d rows)", parsed_path, len(parsed_df))

        failures_path = OUTPUT_DIR / "nlp_parse_failures.csv"
        failures_df.to_csv(failures_path, index=False)
        logger.info("Wrote %s (%d rows) — Sprint 1's output/parse_failures.csv is untouched.", failures_path, len(failures_df))

        cross_df = cross_validate(conn, parsed_df)
        cross_path = OUTPUT_DIR / "nlp_cross_validation.csv"
        cross_df.to_csv(cross_path, index=False)
        n_flagged = int(cross_df["divergence_flag"].sum()) if not cross_df.empty else 0
        logger.info(
            "Wrote %s (%d comparable rows, %d flagged for manual review, threshold=5pp)",
            cross_path, len(cross_df), n_flagged,
        )
    finally:
        conn.close()


if __name__ == "__main__":
    main()
