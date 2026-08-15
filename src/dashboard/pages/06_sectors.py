"""
06_sectors.py
===============
Sprint 4, Day 25 — Sector Analysis Screen.

Sector dropdown, bubble chart (X=Revenue, Y=ROE, size=Market Cap,
colour=sub_sector), and a sector median KPI bar chart below it.
"""

import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

UTILS_DIR = Path(__file__).resolve().parents[1] / "utils"
if str(UTILS_DIR) not in sys.path:
    sys.path.insert(0, str(UTILS_DIR))

import charts  # noqa: E402
import db  # noqa: E402
from theme import render_hero_header  # noqa: E402

DB_PATH = Path(__file__).resolve().parents[3] / "data" / "nifty100.db"

render_hero_header(
    title="Sector & Sub-Sector Intelligence",
    subtitle="Macro sector positioning, revenue vs ROE bubble map, and sector median profitability comparisons",
    icon="🏭",
)

sectors_df = db.get_sectors()
broad_sectors = sorted(sectors_df["broad_sector"].dropna().unique().tolist())
selected_sector = st.selectbox("Filter Sector Group", ["All Sectors"] + broad_sectors)


@st.cache_data(ttl=600)
def _sector_bubble_data():
    conn = sqlite3.connect(DB_PATH)
    try:
        fr = pd.read_sql("SELECT * FROM financial_ratios", conn)
        pl = pd.read_sql("SELECT company_id, year, sales FROM profitandloss", conn)
        mc = pd.read_sql("SELECT company_id, year, market_cap_crore FROM market_cap", conn)
        sectors = pd.read_sql("SELECT company_id, broad_sector, sub_sector FROM sectors", conn)
        companies = pd.read_sql("SELECT id, company_name FROM companies", conn)
    finally:
        conn.close()

    fr_latest = fr.dropna(subset=["net_profit_margin_pct"]).sort_values("year").groupby("company_id", as_index=False).tail(1)
    fr_latest = fr_latest.merge(pl, on=["company_id", "year"], how="left")
    mc_latest = mc.sort_values("year").groupby("company_id", as_index=False).tail(1)
    df = fr_latest.merge(mc_latest[["company_id", "market_cap_crore"]], on="company_id", how="left")
    df = df.merge(sectors, on="company_id", how="left")
    df = df.merge(companies, left_on="company_id", right_on="id", how="left")
    return df


bubble_data = _sector_bubble_data()
if selected_sector != "All Sectors":
    bubble_data = bubble_data[bubble_data["broad_sector"] == selected_sector]

plot_data = bubble_data.dropna(subset=["sales", "return_on_equity_pct", "market_cap_crore"])
if plot_data.empty:
    st.info("No plottable data for this selection (missing sales / ROE / market cap).")
else:
    st.plotly_chart(charts.sector_bubble_chart(plot_data), use_container_width=True)
    st.caption("📊 Bubble size (Market Cap) is derived from `market_cap.xlsx`, a SIMULATED dataset.")

st.divider()

median_data = bubble_data.groupby("broad_sector").agg(
    median_roe=("return_on_equity_pct", "median")
).reset_index()
if not median_data.empty:
    st.plotly_chart(
        charts.sector_median_kpi_bar_chart(median_data, "median_roe", "ROE (%)"),
        use_container_width=True,
    )
else:
    st.info("No sector median data available.")
