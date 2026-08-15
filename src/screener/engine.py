"""
engine.py
==========
Sprint 3, Day 15-16 — Screener Filter Engine + 6 Preset Screeners.

Loads config/screener_config.yaml and applies threshold filters to the
company snapshot (src/screener/snapshot.py, itself built from
financial_ratios + market_cap + profitandloss).

Supports all 15 documented filterable metrics (plus dividend_payout_max,
added to support the Dividend Champion preset — see the config file's
comment for why), sector-aware D/E skipping for Financials, and the
'Debt Free' == infinite-ICR convention.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from composite_score import compute_screener_composite_score  # noqa: E402
from snapshot import load_snapshot  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
CONFIG_PATH = PROJECT_ROOT / "config" / "screener_config.yaml"


def load_config() -> dict:
    """Load config."""
    return yaml.safe_load(CONFIG_PATH.read_text())


def _apply_single_filter(df: pd.DataFrame, filter_def: dict, threshold: float) -> pd.Series:
    """Returns a boolean Series: True where the row PASSES this filter."""
    col = filter_def["column"]
    direction = filter_def["direction"]
    skip_financials = filter_def.get("skip_financials", False)
    debt_free_infinite = filter_def.get("debt_free_is_infinite", False)

    values = df[col]

    if debt_free_infinite:
        # A 'Debt Free' company always passes any ICR minimum threshold.
        is_debt_free = df.get("icr_label", pd.Series("", index=df.index)) == "Debt Free"
    else:
        is_debt_free = pd.Series(False, index=df.index)

    if direction == "min":
        passes = values >= threshold
    elif direction == "max":
        passes = values <= threshold
    elif direction == "eq":
        passes = values == threshold
    else:
        raise ValueError(f"Unknown filter direction: {direction}")

    # None/NaN values fail by default (can't evaluate the condition) —
    # EXCEPT where debt_free_infinite overrides to a pass.
    passes = passes.fillna(False) | is_debt_free

    if skip_financials:
        is_financials = df.get("broad_sector", pd.Series("", index=df.index)) == "Financials"
        passes = passes | is_financials

    return passes


def _de_declining_yoy(conn: sqlite3.Connection, company_ids) -> pd.Series:
    """
    Special filter for Turnaround Watch: True if the company's D/E in
    its latest year is lower than in the prior year (i.e. deleveraging).
    Financials-sector companies and companies with <2 years of D/E data
    return False (not applicable) rather than raising.
    """
    fr = pd.read_sql("SELECT company_id, year, debt_to_equity FROM financial_ratios", conn)
    fr = fr.dropna(subset=["debt_to_equity"]).sort_values(["company_id", "year"])
    result = {}
    for cid in company_ids:
        hist = fr[fr["company_id"] == cid]
        if len(hist) < 2:
            result[cid] = False
            continue
        latest_de = hist.iloc[-1]["debt_to_equity"]
        prior_de = hist.iloc[-2]["debt_to_equity"]
        result[cid] = latest_de < prior_de
    return pd.Series(result)


def apply_preset(df: pd.DataFrame, config: dict, preset_key: str, conn: sqlite3.Connection) -> pd.DataFrame:
    """Apply preset."""
    preset = config["presets"][preset_key]
    filters = config["filters"]

    mask = pd.Series(True, index=df.index)
    for filter_key, threshold in preset.get("filters", {}).items():
        filter_def = filters[filter_key]
        mask &= _apply_single_filter(df, filter_def, threshold)

    for special in preset.get("special_filters", []):
        if special == "de_declining_yoy":
            de_declining = _de_declining_yoy(conn, df["company_id"].tolist())
            mask &= df["company_id"].map(de_declining).fillna(False)
        else:
            raise ValueError(f"Unknown special filter: {special}")

    return df[mask].copy()


SLIDER_METRICS = {
    "roe_min": {"column": "return_on_equity_pct", "direction": "min", "label": "ROE min (%)"},
    "de_max": {"column": "debt_to_equity", "direction": "max", "skip_financials": True, "label": "D/E max"},
    "fcf_min": {"column": "free_cash_flow_cr", "direction": "min", "label": "FCF min (\u20b9 Cr)"},
    "revenue_cagr_5yr_min": {"column": "revenue_cagr_5yr", "direction": "min", "label": "Revenue CAGR 5yr min (%)"},
    "pat_cagr_5yr_min": {"column": "pat_cagr_5yr", "direction": "min", "label": "PAT CAGR 5yr min (%)"},
    "opm_min": {"column": "operating_profit_margin_pct", "direction": "min", "label": "OPM min (%)"},
    "pe_max": {"column": "pe_ratio", "direction": "max", "label": "P/E max"},
    "pb_max": {"column": "pb_ratio", "direction": "max", "label": "P/B max"},
    "dividend_yield_min": {"column": "dividend_yield_pct", "direction": "min", "label": "Dividend Yield min (%)"},
    "icr_min": {"column": "interest_coverage", "direction": "min", "debt_free_is_infinite": True, "label": "ICR min"},
}

# Preset -> slider-key defaults, used to auto-fill sliders when a preset
# button is clicked on the dashboard (Day 24). Not every preset filter
# key maps 1:1 onto a slider (e.g. de_eq / dividend_payout_max aren't
# sliders) — those are simply left at the slider's default (no-op) value.
PRESET_SLIDER_DEFAULTS = {
    "quality_compounder": {"roe_min": 15, "de_max": 1.0, "fcf_min": 0, "revenue_cagr_5yr_min": 10},
    "value_pick": {"pe_max": 35, "pb_max": 5.0, "de_max": 2.0, "dividend_yield_min": 1},
    "growth_accelerator": {"pat_cagr_5yr_min": 20, "revenue_cagr_5yr_min": 15, "de_max": 2.0},
    "dividend_champion": {"dividend_yield_min": 2, "fcf_min": 0},
    "debt_free_blue_chip": {"de_max": 0, "roe_min": 12},
    "turnaround_watch": {"revenue_cagr_3yr_min": 10, "fcf_min": 0},
}


SCREENER_DISPLAY_COLUMNS = [
    "company_id", "company_name", "broad_sector", "screener_composite_score",
    "return_on_equity_pct", "debt_to_equity", "free_cash_flow_cr",
    "revenue_cagr_5yr", "pat_cagr_5yr", "pe_ratio", "pb_ratio", "dividend_yield_pct", "interest_coverage",
]


def build_csv_export(result: pd.DataFrame) -> str:
    """
    Builds the exact CSV string the Screener page's download button
    serves — factored out so it's directly unit-testable (verifying
    headers/content) without needing a Streamlit runtime.
    """
    cols = [c for c in SCREENER_DISPLAY_COLUMNS if c in result.columns]
    return result[cols].to_csv(index=False)


def apply_slider_filters(df: pd.DataFrame, slider_values: dict) -> pd.DataFrame:
    """
    Applies a dict of {slider_key: threshold} to the snapshot DataFrame
    using the same pass/fail semantics as apply_preset() (Financials
    D/E skip, Debt-Free-is-infinite ICR). A slider left at its
    no-op/minimum default should be passed with a threshold that
    doesn't exclude anyone (the calling page is responsible for that,
    e.g. defaulting sliders to the metric's observed minimum).
    """
    mask = pd.Series(True, index=df.index)
    for key, threshold in slider_values.items():
        if key not in SLIDER_METRICS:
            continue
        filter_def = SLIDER_METRICS[key]
        mask &= _apply_single_filter(df, filter_def, threshold)
    return df[mask].copy()



    """
    Runs a single preset screener end-to-end: loads the snapshot,
    applies the preset's filters, attaches the screener composite
    score, and returns a sorted DataFrame (composite score descending).
    """
    config = load_config()
    conn = sqlite3.connect(DB_PATH)
    try:
        snapshot = load_snapshot()
        composite = compute_screener_composite_score(snapshot, conn, sector_relative=False)
        snapshot = snapshot.set_index("company_id")
        snapshot["screener_composite_score"] = composite
        snapshot = snapshot.reset_index()

        result = apply_preset(snapshot, config, preset_key, conn)
        result = result.sort_values("screener_composite_score", ascending=False)
    finally:
        conn.close()
    return result


def run_all_presets() -> dict:
    """Returns {preset_key: result_dataframe} for all 6 presets."""
    config = load_config()
    conn = sqlite3.connect(DB_PATH)
    results = {}
    try:
        snapshot = load_snapshot()
        composite = compute_screener_composite_score(snapshot, conn, sector_relative=False)
        snapshot_indexed = snapshot.set_index("company_id")
        snapshot_indexed["screener_composite_score"] = composite
        snapshot = snapshot_indexed.reset_index()

        for preset_key in config["presets"]:
            result = apply_preset(snapshot, config, preset_key, conn)
            result = result.sort_values("screener_composite_score", ascending=False)
            results[preset_key] = result
    finally:
        conn.close()
    return results


if __name__ == "__main__":
    results = run_all_presets()
    for key, df in results.items():
        print(f"{key}: {len(df)} companies")
        print(df[["company_id", "company_name", "screener_composite_score"]].head(5).to_string(index=False))
        print()
