"""
07_capital.py
===============
Sprint 4, Day 25 — Capital Allocation Map Screen.

Treemap of all 92 companies grouped by their capital allocation
pattern (from Sprint 2's output/capital_allocation.csv).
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
    title="Capital Allocation Strategy Map",
    subtitle="Interactive treemap mapping Nifty 100 companies across 8 cash-flow patterns (CFO, CFI, CFF directional flows)",
    icon="🗺️",
)

st.info(
    "💡 **Purpose of Capital Allocation Mapping:**\n\n"
    "This map analyzes directional cash flows (**CFO**: Operations, **CFI**: Investing/CapEx, **CFF**: Financing/Debt/Dividends) "
    "to categorize how companies allocate capital:\n"
    "• **Reinvestor** (`+CFO, -CFI, -CFF`): Operating cash covers CapEx and debt reduction.\n"
    "• **Growth Funded by Debt** (`-CFO, -CFI, +CFF`): High growth/expansion funded by external borrowing.\n"
    "• **Shareholder Returns / Deleveraging**: Cash flow directed primarily to dividends or buybacks.\n"
    "• **Liquidating Assets**: Asset sales used to fund operational cash shortfalls."
)

capital_df = db.get_capital_allocation()

if capital_df.empty:
    st.warning("`output/capital_allocation.csv` not found — run `make ratios` first.")
else:
    # Filter out interim 'No Data' rows to take the latest complete annual pattern per company
    valid_capital = capital_df[capital_df["pattern_label"] != "No Data"]
    latest = valid_capital.sort_values("year").groupby("company_id", as_index=False).tail(1)
    patterns = sorted(latest["pattern_label"].dropna().unique().tolist())

    fig = charts.capital_allocation_treemap(latest)
    selection_event = st.plotly_chart(
        fig, use_container_width=True, on_select="rerun", selection_mode=("points",), key="capital_treemap"
    )

    st.divider()
    st.subheader("🔍 Explore Companies by Allocation Strategy")

    clicked_pattern = None
    if selection_event and selection_event.selection and selection_event.selection.get("points"):
        clicked_label = selection_event.selection["points"][0].get("label")
        if clicked_label in patterns:
            clicked_pattern = clicked_label

    dropdown_default_index = patterns.index(clicked_pattern) if clicked_pattern in patterns else 0
    selected_pattern = st.selectbox(
        "Select Capital Allocation Pattern (or click a box in treemap above)",
        patterns, index=dropdown_default_index,
    )
    active_pattern = clicked_pattern or selected_pattern

    companies = db.get_companies()
    filtered = latest[latest["pattern_label"] == active_pattern]
    filtered = filtered.merge(companies[["id", "company_name", "broad_sector"]], left_on="company_id", right_on="id", how="left")

    st.markdown(f"#### **{len(filtered)} companies** classified under pattern: *{active_pattern}*")
    st.dataframe(
        filtered[["company_id", "company_name", "broad_sector", "cfo_sign", "cfi_sign", "cff_sign"]].rename(
            columns={
                "company_id": "Ticker", "company_name": "Company Name", "broad_sector": "Sector",
                "cfo_sign": "CFO Sign", "cfi_sign": "CFI Sign", "cff_sign": "CFF Sign"
            }
        ),
        use_container_width=True, hide_index=True,
    )
