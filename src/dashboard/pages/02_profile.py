"""
02_profile.py
===============
Sprint 4, Day 23 — Company Profile Screen.

Search box with autocomplete-style dropdown, company card, 6 KPI
tiles, 10-year Revenue/Profit bar chart, ROE/ROCE dual-axis line
chart, and pros/cons badges.
"""

import sys
import time
from pathlib import Path

import streamlit as st

UTILS_DIR = Path(__file__).resolve().parents[1] / "utils"
if str(UTILS_DIR) not in sys.path:
    sys.path.insert(0, str(UTILS_DIR))

import charts  # noqa: E402
import db  # noqa: E402
from data_quality import get_data_quality_warning  # noqa: E402
from theme import render_con_item, render_hero_header, render_pro_item  # noqa: E402

render_hero_header(
    title="Company Financial Profile",
    subtitle="Detailed company scorecard, 10-year P&L trends, capital ratios, and automated Pros & Cons",
    icon="🏢",
)

_t0 = time.time()

query = st.text_input("Search company name or ticker symbol", placeholder="e.g. RELIANCE, TCS, INFY, HDFCBANK")

selected_ticker = None
if query:
    matches = db.search_companies(query)
    if matches.empty:
        st.warning("No matching ticker found — please try another query")
    else:
        options = [f"{row['id']} — {row['company_name']}" for _, row in matches.iterrows()]
        choice = st.selectbox("Select Matching Company", options)
        selected_ticker = choice.split(" — ")[0] if choice else None
else:
    # Default to RELIANCE for immediate preview
    selected_ticker = "RELIANCE"

if selected_ticker:
    companies = db.get_companies()
    row = companies[companies["id"] == selected_ticker]

    if row.empty:
        st.warning("Ticker not found — please try another")
    else:
        row = row.iloc[0]

        dq = get_data_quality_warning(selected_ticker)
        if dq:
            short_reason, detail, discovered_in = dq
            st.warning(f"⚠️ **Data Quality Notice — {short_reason}**\n\n{detail}\n\n*Source Audit: {discovered_in}*")

        st.markdown(f"### {row['company_name']} (`{selected_ticker}`)")
        c1, c2, c3 = st.columns(3)
        c1.markdown(f"**Broad Sector:** `{row['broad_sector'] or 'N/A'}`")
        c2.markdown(f"**Sub-sector:** `{row['sub_sector'] or 'N/A'}`")
        c3.markdown(f"**Ticker Symbol:** `{selected_ticker}`")
        
        if row['about_company']:
            st.info(f"💡 {row['about_company']}")

        st.divider()

        ratios = db.get_ratios(selected_ticker)
        if ratios.empty:
            st.info("No financial ratio history available for this company.")
        else:
            latest = ratios.sort_values("year").iloc[-1]

            k1, k2, k3, k4, k5, k6 = st.columns(6)

            def _fmt(v, suffix=""):
                return f"{v:.2f}{suffix}" if v is not None and v == v else "N/A"

            k1.metric("ROE", _fmt(latest.get("return_on_equity_pct"), "%"))
            k2.metric("ROCE", _fmt(latest.get("return_on_capital_employed_pct"), "%"))
            k3.metric("Net Margin", _fmt(latest.get("net_profit_margin_pct"), "%"))
            k4.metric("Debt / Equity", _fmt(latest.get("debt_to_equity")))
            k5.metric("Rev CAGR (5Yr)", _fmt(latest.get("revenue_cagr_5yr"), "%"))
            k6.metric("FCF (₹ Cr)", _fmt(latest.get("free_cash_flow_cr")))

            st.divider()

            pl = db.get_pl(selected_ticker)
            chart_col1, chart_col2 = st.columns(2)
            with chart_col1:
                if not pl.empty:
                    st.plotly_chart(charts.revenue_profit_bar_chart(pl.tail(10)), use_container_width=True)
                else:
                    st.info("No P&L history available.")
            with chart_col2:
                st.plotly_chart(charts.roe_roce_dual_axis_chart(ratios.tail(10)), use_container_width=True)

        st.divider()
        st.subheader("💡 Automated Pros & Cons Analysis")
        pros_cons = db.get_pros_cons(selected_ticker)
        if pros_cons.empty:
            st.caption("No pros/cons data available for this company.")
        else:
            pc1, pc2 = st.columns(2)
            with pc1:
                st.markdown("#### **Strengths & Pros**")
                for pro in pros_cons["pros"].dropna().unique():
                    render_pro_item(pro)
            with pc2:
                st.markdown("#### **Risks & Cons**")
                for con in pros_cons["cons"].dropna().unique():
                    render_con_item(con)

elapsed = time.time() - _t0
if selected_ticker:
    st.caption(f"⚡ Page rendered in {elapsed:.2f}s")
