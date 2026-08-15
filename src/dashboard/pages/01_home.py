"""
01_home.py
===========
Sprint 4, Day 23 — Home Screen.

6 summary KPI tiles, sector breakdown donut chart, top-5 companies by
composite quality score, and a year selector in the sidebar that
updates all metrics.
"""

import math
import sys
from pathlib import Path

import streamlit as st

UTILS_DIR = Path(__file__).resolve().parents[1] / "utils"
if str(UTILS_DIR) not in sys.path:
    sys.path.insert(0, str(UTILS_DIR))

import charts  # noqa: E402
import metrics  # noqa: E402
from theme import render_hero_header  # noqa: E402


def _fmt(value, template):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "N/A"
    return template.format(value)


render_hero_header(
    title="Nifty 100 Financial Overview",
    subtitle="Platform-wide fundamental financial intelligence, sector composition, and top quality rankings",
    icon="🏠",
)

YEAR_OPTIONS = ["Latest available"] + [f"{y}-03" for y in range(2024, 2018, -1)]
selected_year_label = st.sidebar.selectbox("Filter Fiscal Year", YEAR_OPTIONS, index=0)
selected_year = None if selected_year_label == "Latest available" else selected_year_label

summary = metrics.compute_home_summary(year=selected_year)

col1, col2, col3, col4, col5, col6 = st.columns(6)
col1.metric("Average ROE", _fmt(summary["avg_roe"], "{:.1f}%"))
col2.metric("Median P/E", _fmt(summary["median_pe"], "{:.1f}x"))
col3.metric("Median D/E", _fmt(summary["median_de"], "{:.2f}"))
col4.metric("Total Companies", summary["total_companies"])
col5.metric("Median Rev CAGR (5Yr)", _fmt(summary["median_revenue_cagr_5yr"], "{:.1f}%"))
col6.metric("Debt-Free Companies", summary["debt_free_count"])

st.caption(
    "⚠️ Note: Average ROE is sensitive to 3 known data-quality outliers (BEL, HAL, INDIGO) "
    "with near-zero balance-sheet denominator ratios. Median figures are non-skewed."
)
st.caption("📊 Median P/E is derived from `market_cap.xlsx`, a SIMULATED dataset (see .env `SIMULATED_DATA_FLAG`).")

st.divider()

left, right = st.columns([1, 1])
with left:
    sectors_df = metrics.sector_breakdown()
    st.plotly_chart(charts.sector_donut_chart(sectors_df), use_container_width=True)

with right:
    st.subheader("🏆 Top 5 Companies — Composite Quality Score")
    top5 = metrics.top5_by_composite_score()
    top5_df = top5.rename(columns={
        "company_id": "Ticker", "company_name": "Company", "composite_quality_score": "Quality Score",
    })
    st.dataframe(top5_df, use_container_width=True, hide_index=True)
