"""
03_screener.py
================
Sprint 4, Day 24 — Screener Screen.

10 metric sliders (sidebar), 6 preset buttons that auto-fill the
sliders, live-updating results table, and a CSV download button.
"""

import sqlite3
import sys
from pathlib import Path

import streamlit as st

SCREENER_DIR = Path(__file__).resolve().parents[3] / "src" / "screener"
UTILS_DIR = Path(__file__).resolve().parents[1] / "utils"

if str(SCREENER_DIR) not in sys.path:
    sys.path.insert(0, str(SCREENER_DIR))
if str(UTILS_DIR) not in sys.path:
    sys.path.insert(0, str(UTILS_DIR))

from composite_score import compute_screener_composite_score  # noqa: E402
from engine import (  # noqa: E402
    PRESET_SLIDER_DEFAULTS,
    SCREENER_DISPLAY_COLUMNS,
    SLIDER_METRICS,
    apply_slider_filters,
    build_csv_export,
)
from snapshot import load_snapshot  # noqa: E402
from theme import render_hero_header  # noqa: E402

DB_PATH = Path(__file__).resolve().parents[3] / "data" / "nifty100.db"

render_hero_header(
    title="Quantitative Financial Screener Engine",
    subtitle="Filter Nifty 100 universe using 10 KPI sliders or 6 analyst presets with real-time scoring",
    icon="🔍",
)

PRESET_LABELS = {
    "quality_compounder": "Quality",
    "value_pick": "Value",
    "growth_accelerator": "Growth",
    "dividend_champion": "Dividend",
    "debt_free_blue_chip": "Debt-Free",
    "turnaround_watch": "Turnaround",
}

if "snapshot_cache" not in st.session_state:
    snap = load_snapshot()
    conn = sqlite3.connect(DB_PATH)
    try:
        snap = snap.set_index("company_id")
        snap["screener_composite_score"] = compute_screener_composite_score(
            snap.reset_index(), conn, sector_relative=False
        ).values
        snap = snap.reset_index()
    finally:
        conn.close()
    st.session_state["snapshot_cache"] = snap

snapshot = st.session_state["snapshot_cache"]


def _default_for(key, meta):
    col = meta["column"]
    series = snapshot[col].dropna()
    if series.empty:
        return 0.0
    return float(series.min()) if meta["direction"] == "min" else float(series.max())


for key, meta in SLIDER_METRICS.items():
    widget_key = f"slider_{key}"
    if widget_key not in st.session_state:
        st.session_state[widget_key] = _default_for(key, meta)

st.sidebar.markdown("### Analyst Presets")
preset_cols = st.sidebar.columns(2)
for i, (preset_key, label) in enumerate(PRESET_LABELS.items()):
    if preset_cols[i % 2].button(label, use_container_width=True):
        for key, meta in SLIDER_METRICS.items():
            preset_val = PRESET_SLIDER_DEFAULTS.get(preset_key, {}).get(key, _default_for(key, meta))
            st.session_state[f"slider_{key}"] = float(preset_val)

st.sidebar.markdown("### Metric Threshold Sliders")
st.sidebar.caption(
    "📊 P/E, P/B, and Dividend Yield sliders use `market_cap.xlsx`, a SIMULATED dataset."
)
slider_values = {}
slider_defaults = {}
for key, meta in SLIDER_METRICS.items():
    col = meta["column"]
    series = snapshot[col].dropna()
    if series.empty:
        continue
    lo, hi = float(series.min()), float(series.max())
    if lo == hi:
        hi = lo + 1.0
    widget_key = f"slider_{key}"
    st.session_state[widget_key] = min(max(st.session_state[widget_key], lo), hi)
    slider_values[key] = st.sidebar.slider(meta["label"], min_value=lo, max_value=hi, key=widget_key)
    slider_defaults[key] = _default_for(key, meta)

active_filters = {
    key: value for key, value in slider_values.items()
    if abs(value - slider_defaults.get(key, value)) > 1e-9
}

result = apply_slider_filters(snapshot, active_filters)
result = result.sort_values("screener_composite_score", ascending=False)

st.write(f"**{len(result)} companies match your filters**")

display_cols = [c for c in SCREENER_DISPLAY_COLUMNS if c in result.columns]
st.dataframe(result[display_cols], use_container_width=True, hide_index=True)

csv_bytes = build_csv_export(result).encode("utf-8")
st.download_button(
    "📥 Download CSV",
    data=csv_bytes,
    file_name="screener_results.csv",
    mime="text/csv",
)
