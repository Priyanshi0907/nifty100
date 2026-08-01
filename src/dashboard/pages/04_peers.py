"""
04_peers.py
=============
Sprint 4, Day 24 — Peer Comparison Screen.

Peer group dropdown (all 11 groups), radar chart of a selected
company's 8 metrics vs peer group average, and a side-by-side KPI table
with the benchmark company row highlighted.
"""

import sys
from pathlib import Path

import numpy as np
import streamlit as st

UTILS_DIR = Path(__file__).resolve().parents[1] / "utils"
if str(UTILS_DIR) not in sys.path:
    sys.path.insert(0, str(UTILS_DIR))

import charts  # noqa: E402
import db  # noqa: E402
from theme import render_hero_header  # noqa: E402

render_hero_header(
    title="Peer Benchmarking & Sector Analysis",
    subtitle="Compare financial metrics across 11 industry peer groups with 8-axis radar charts & gold benchmark highlighting",
    icon="👥",
)

groups = db.get_peer_groups()
group_name = st.selectbox("Select Peer Group Industry", groups)

peers = db.get_peers(group_name)

if peers.empty:
    st.warning("No peer data available for this group.")
else:
    company_options = peers["company_id"].tolist()
    focus_company = st.selectbox("Select Focus Company to Compare", company_options)

    AXIS_COLS = [
        "return_on_equity_pct", "return_on_capital_employed_pct", "net_profit_margin_pct",
        "debt_to_equity", "free_cash_flow_cr", "pat_cagr_5yr", "revenue_cagr_5yr", "composite_quality_score",
    ]
    AXIS_LABELS = ["ROE", "ROCE", "NPM", "D/E (inv)", "FCF", "PAT CAGR (5Y)", "Rev CAGR (5Y)", "Quality Score"]

    def _winsorized_scale(series, p_low=10, p_high=90):
        valid = series.dropna()
        if valid.empty:
            return series.apply(lambda v: None)
        lo, hi = np.percentile(valid, [p_low, p_high])
        if hi == lo:
            return series.apply(lambda v: 50.0 if v == v else None)
        clipped = series.clip(lower=lo, upper=hi)
        return (clipped - lo) / (hi - lo) * 100

    scored = peers.copy()
    for col in AXIS_COLS:
        if col not in scored.columns:
            scored[col] = None
        if col == "debt_to_equity":
            scored[f"{col}_score"] = 100 - _winsorized_scale(scored[col])
        else:
            scored[f"{col}_score"] = _winsorized_scale(scored[col])

    score_cols = [f"{c}_score" for c in AXIS_COLS]
    peer_avg = scored[score_cols].mean(numeric_only=True).fillna(0).tolist()

    focus_row = scored[scored["company_id"] == focus_company]
    if not focus_row.empty:
        company_values = focus_row.iloc[0][score_cols].fillna(0).tolist()
        fig = charts.peer_radar_chart(
            AXIS_LABELS, company_values, peer_avg, focus_company, f"{group_name} Average"
        )
        st.plotly_chart(fig, use_container_width=True)

    st.subheader(f"📊 {group_name} — Side-by-Side Financial Table")
    display_cols = ["company_id", "company_name", "is_benchmark"] + AXIS_COLS
    display_cols = [c for c in display_cols if c in peers.columns]
    table = peers[display_cols].copy()

    def _highlight_benchmark(row):
        color = "background-color: rgba(234, 179, 8, 0.25); font-weight: bold;" if row.get("is_benchmark") == 1 else ""
        return [color] * len(row)

    st.dataframe(
        table.style.apply(_highlight_benchmark, axis=1),
        use_container_width=True, hide_index=True,
    )
