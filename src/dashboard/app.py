"""
app.py
=======
Sprint 4, Day 22 — Nifty 100 Analytics dashboard entry point.

Run with:
    streamlit run src/dashboard/app.py
"""

import sys
from pathlib import Path

import streamlit as st

UTILS_DIR = Path(__file__).resolve().parent / "utils"
if str(UTILS_DIR) not in sys.path:
    sys.path.insert(0, str(UTILS_DIR))

from theme import apply_custom_theme  # noqa: E402

st.set_page_config(
    page_title="Nifty 100 Financial Intelligence Platform",
    layout="wide",
    initial_sidebar_state="expanded",
    page_icon="📈",
)

# Apply global dark glass theme
apply_custom_theme()

PAGES_DIR = Path(__file__).resolve().parent / "pages"

pages = [
    st.Page(str(PAGES_DIR / "01_home.py"), title="Home", icon="🏠", default=True),
    st.Page(str(PAGES_DIR / "02_profile.py"), title="Company Profile", icon="🏢"),
    st.Page(str(PAGES_DIR / "03_screener.py"), title="Screener Engine", icon="🔍"),
    st.Page(str(PAGES_DIR / "04_peers.py"), title="Peer Comparison", icon="👥"),
    st.Page(str(PAGES_DIR / "05_trends.py"), title="Trend Analysis", icon="📉"),
    st.Page(str(PAGES_DIR / "06_sectors.py"), title="Sector Analysis", icon="🏭"),
    st.Page(str(PAGES_DIR / "07_capital.py"), title="Capital Allocation Map", icon="🗺️"),
    st.Page(str(PAGES_DIR / "08_reports.py"), title="Reports & Downloads", icon="📄"),
]

st.sidebar.markdown("### 📊 Nifty 100 Intelligence")
st.sidebar.caption("Financial Intelligence Platform · Sprints 1–5")
st.sidebar.markdown("---")

nav = st.navigation(pages)
nav.run()
