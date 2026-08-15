"""
composite_score.py
====================
Sprint 3, Day 17 — Screener Composite Quality Score.

IMPORTANT: this is a DIFFERENT score from Sprint 2's
`financial_ratios.composite_quality_score` (which uses 30% ROE + 25%
FCF + 25% ROCE + 20% D/E, per the Ratio Engine spec, Section 13). This
module implements the SCREENER's own composite score, per the Sprint 3
spec's explicit weighting:

    35% Profitability  = ROE 15% + ROCE 10% + NPM 10%
    30% Cash Quality   = FCF CAGR 15% + CFO/PAT ratio 10% + FCF>0 flag 5%
    20% Growth         = Revenue CAGR 10% + PAT CAGR 10%
    15% Leverage       = D/E score 10% + ICR score 5%

Both scores are kept in the platform under different names
(`composite_quality_score` vs `screener_composite_score`) rather than
one overwriting the other — they serve different purposes (general
health scoring vs screener ranking) and a future analyst comparing them
should be able to see both.

Notes on inputs not otherwise computed in Sprint 2:
  - FCF CAGR: not computed in Sprint 2. Computed here (5yr window) by
    reusing src/analytics/cagr.py against each company's
    free_cash_flow_cr history.
  - CFO/PAT ratio: reuses `cfo_quality_score` from financial_ratios
    (already a 5-year trailing CFO/PAT average — exactly what this
    component needs).
  - ICR for scoring purposes: a 'Debt Free' company (icr_label ==
    'Debt Free') is scored as ICR = 999, per the project's own KPI
    Reference convention (Section 13: "999 displayed as 'Debt Free'").
    This large sentinel is then winsorised like every other metric, so
    it simply lands at the top of the P90 cap rather than distorting
    the scale.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_ANALYTICS = Path(__file__).resolve().parents[1] / "analytics"
if str(_ANALYTICS) not in sys.path:
    sys.path.insert(0, str(_ANALYTICS))
from cagr import cagr_for_windows  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"


def _winsorized_scale(series: pd.Series, p_low=10, p_high=90) -> pd.Series:
    """Scale a metric to 0-100 using P10/P90 winsorisation."""
    valid = series.dropna()
    if valid.empty:
        return pd.Series([None] * len(series), index=series.index)
    lo, hi = np.percentile(valid, [p_low, p_high])
    if hi == lo:
        return pd.Series([50.0 if pd.notna(v) else None for v in series], index=series.index)
    clipped = series.clip(lower=lo, upper=hi)
    return (clipped - lo) / (hi - lo) * 100


def compute_fcf_cagr_5yr(conn: sqlite3.Connection) -> pd.Series:
    """Per-company 5yr FCF CAGR, computed from financial_ratios.free_cash_flow_cr history."""
    fr = pd.read_sql("SELECT company_id, year, free_cash_flow_cr FROM financial_ratios ORDER BY year", conn)
    results = {}
    for company_id, grp in fr.groupby("company_id"):
        pairs = list(zip(grp["year"], grp["free_cash_flow_cr"]))
        cagr_dict = cagr_for_windows(pairs, windows=(5,))
        results[company_id] = cagr_dict[5][0]
    return pd.Series(results, name="fcf_cagr_5yr")


def _weighted_average(components) -> pd.Series:
    """Combine (score, weight) pairs, re-normalising weights over only the
    components that are actually present for each row (rather than
    treating a missing component as a hard zero)."""
    index = components[0][0].index
    weighted_sum = pd.Series(0.0, index=index)
    weight_total = pd.Series(0.0, index=index)
    for score, weight in components:
        present = score.notna()
        weighted_sum = weighted_sum + score.fillna(0) * weight * present
        weight_total = weight_total + weight * present
    return weighted_sum / weight_total.replace(0, np.nan)


def compute_screener_composite_score(snapshot: pd.DataFrame, conn: sqlite3.Connection, sector_relative: bool = False) -> pd.Series:
    """
    Computes the Day 17 screener composite score (0-100) for every row
    in `snapshot`. If sector_relative=True, winsorisation is done
    within each broad_sector group instead of across the full universe.
    Returns a Series indexed by company_id.
    """
    df = snapshot.copy().reset_index(drop=True)

    fcf_cagr = compute_fcf_cagr_5yr(conn)
    df["fcf_cagr_5yr"] = df["company_id"].map(fcf_cagr)
    df["_icr_for_scoring"] = df.apply(
        lambda r: 999.0 if r["icr_label"] == "Debt Free" else r["interest_coverage"], axis=1
    )
    df["_fcf_positive_flag"] = (df["free_cash_flow_cr"] > 0).astype(float)

    def scale(colname: str) -> pd.Series:
        """Scale."""
        if sector_relative:
            return df.groupby("broad_sector")[colname].transform(lambda s: _winsorized_scale(s))
        return _winsorized_scale(df[colname])

    roe_score = scale("return_on_equity_pct")
    roce_score = scale("return_on_capital_employed_pct")
    npm_score = scale("net_profit_margin_pct")
    fcf_cagr_score = scale("fcf_cagr_5yr")
    cfo_pat_score = scale("cfo_quality_score")
    rev_cagr_score = scale("revenue_cagr_5yr")
    pat_cagr_score = scale("pat_cagr_5yr")
    de_score = 100 - scale("debt_to_equity")
    icr_score = scale("_icr_for_scoring")
    fcf_flag_score = df["_fcf_positive_flag"] * 100

    components = [
        (roe_score, 0.15), (roce_score, 0.10), (npm_score, 0.10),               # Profitability 35%
        (fcf_cagr_score, 0.15), (cfo_pat_score, 0.10), (fcf_flag_score, 0.05),   # Cash Quality 30%
        (rev_cagr_score, 0.10), (pat_cagr_score, 0.10),                          # Growth 20%
        (de_score, 0.10), (icr_score, 0.05),                                     # Leverage 15%
    ]
    score = _weighted_average(components)
    score.index = df["company_id"]
    return score
