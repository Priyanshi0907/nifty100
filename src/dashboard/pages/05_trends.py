"""
05_trends.py
==============
Sprint 4, Day 25 — Trend Analysis Screen.

Company search + multi-metric selector (overlay up to 3 metrics),
10-year line chart with YoY % change annotations.
"""

import sys
from pathlib import Path

import streamlit as st

UTILS_DIR = Path(__file__).resolve().parents[1] / "utils"
if str(UTILS_DIR) not in sys.path:
    sys.path.insert(0, str(UTILS_DIR))

import charts  # noqa: E402
import db  # noqa: E402
from theme import render_hero_header  # noqa: E402

render_hero_header(
    title="Historical Financial Trend Analysis",
    subtitle="Overlay up to 3 financial KPIs on 10-year trendlines with dynamic Year-over-Year (YoY %) annotations",
    icon="📉",
)

METRIC_OPTIONS = {
    "Revenue (Sales)": None,
    "Net Profit": None,
    "ROE %": "return_on_equity_pct",
    "ROCE %": "return_on_capital_employed_pct",
    "Net Profit Margin %": "net_profit_margin_pct",
    "D/E": "debt_to_equity",
    "Free Cash Flow (₹ Cr)": "free_cash_flow_cr",
    "EPS (₹)": "earnings_per_share",
}

query = st.text_input("Search by company name or ticker", placeholder="e.g. INFY, TCS, RELIANCE, HDFCBANK")

selected_ticker = None
if query:
    matches = db.search_companies(query)
    if matches.empty:
        st.warning("Ticker not found — please try another query")
    else:
        options = [f"{row['id']} — {row['company_name']}" for _, row in matches.iterrows()]
        choice = st.selectbox("Select Company", options)
        selected_ticker = choice.split(" — ")[0] if choice else None
else:
    selected_ticker = "INFY"

selected_metrics = st.multiselect(
    "Select Metrics to Overlay (up to 3)", list(METRIC_OPTIONS.keys()), default=["ROE %", "ROCE %"], max_selections=3
)

if selected_ticker and selected_metrics:
    ratios = db.get_ratios(selected_ticker)
    pl = db.get_pl(selected_ticker)

    if ratios.empty and pl.empty:
        st.info("No historical data available for this company.")
    else:
        base = ratios[["year"]].copy() if not ratios.empty else pl[["year"]].copy()
        base = base.drop_duplicates().sort_values("year")

        merged = base.merge(ratios, on="year", how="left") if not ratios.empty else base
        if not pl.empty:
            merged = merged.merge(pl[["year", "sales", "net_profit"]], on="year", how="left", suffixes=("", "_pl"))

        plot_cols = []
        for label in selected_metrics:
            if label == "Revenue (Sales)":
                if "Revenue (Sales)" not in merged.columns:
                    merged = merged.rename(columns={"sales": "Revenue (Sales)"})
                plot_cols.append("Revenue (Sales)")
            elif label == "Net Profit":
                if "Net Profit" not in merged.columns:
                    merged = merged.rename(columns={"net_profit": "Net Profit"})
                plot_cols.append("Net Profit")
            else:
                col = METRIC_OPTIONS[label]
                if label not in merged.columns:
                    merged = merged.rename(columns={col: label})
                plot_cols.append(label)

        merged = merged.tail(10)
        fig = charts.trend_line_chart(merged, plot_cols, selected_ticker)
        st.plotly_chart(fig, use_container_width=True)
elif selected_ticker:
    st.info("Select at least one metric above to render trend chart.")
