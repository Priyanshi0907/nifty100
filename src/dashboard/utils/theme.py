"""
theme.py
========
Custom CSS design system & UI component library for Nifty 100 Financial Intelligence Platform.
Provides glassmorphism cards, glowing metrics, polished typography, and vibrant visual hierarchy.
"""

import streamlit as st


def apply_custom_theme():
    """Injects high-end glassmorphism dark theme CSS into Streamlit."""
    custom_css = """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    /* Main Container Padding */
    .block-container {
        padding-top: 2.2rem;
        padding-bottom: 3rem;
        max-width: 1400px;
    }

    /* Glassmorphism Metric Cards */
    [data-testid="stMetric"] {
        background: linear-gradient(135deg, rgba(30, 41, 59, 0.6) 0%, rgba(15, 23, 42, 0.75) 100%);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 14px;
        padding: 1.1rem 1.25rem;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.25);
        backdrop-filter: blur(12px);
        transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
        position: relative;
        overflow: hidden;
    }
    
    [data-testid="stMetric"]::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        width: 100%;
        height: 3px;
        background: linear-gradient(90deg, #6366f1 0%, #a855f7 50%, #ec4899 100%);
    }

    [data-testid="stMetric"]:hover {
        transform: translateY(-3px);
        box-shadow: 0 12px 40px 0 rgba(99, 102, 241, 0.25);
        border-color: rgba(99, 102, 241, 0.35);
    }

    [data-testid="stMetricLabel"] {
        font-size: 0.825rem !important;
        font-weight: 600 !important;
        text-transform: uppercase !important;
        letter-spacing: 0.06em !important;
        color: #94a3b8 !important;
    }

    [data-testid="stMetricValue"] {
        font-size: 1.75rem !important;
        font-weight: 800 !important;
        background: linear-gradient(180deg, #ffffff 0%, #cbd5e1 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        letter-spacing: -0.02em;
    }

    /* Sidebar Styling */
    [data-testid="stSidebar"] {
        background-color: #0b0f19;
        border-right: 1px solid rgba(255, 255, 255, 0.06);
    }

    /* Navigation Menu Styling */
    [data-testid="stSidebarNav"] {
        padding-top: 1rem;
    }

    /* Custom Header Container */
    .nifty-hero-header {
        background: linear-gradient(135deg, rgba(30, 41, 59, 0.6) 0%, rgba(15, 23, 42, 0.8) 100%);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 16px;
        padding: 1.5rem 2rem;
        margin-bottom: 2rem;
        box-shadow: 0 10px 30px -10px rgba(0, 0, 0, 0.3);
    }

    .nifty-hero-title {
        font-size: 2.1rem;
        font-weight: 800;
        background: linear-gradient(90deg, #ffffff 0%, #cbd5e1 50%, #94a3b8 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0 0 0.4rem 0;
        letter-spacing: -0.03em;
    }

    .nifty-hero-subtitle {
        font-size: 1rem;
        color: #94a3b8;
        margin: 0;
        font-weight: 400;
    }

    /* Sleek Dark Slate Buttons (Completely removing blue/purple neon) */
    div[data-testid="stButton"] > button,
    div[data-testid="stDownloadButton"] > button,
    button[kind="secondary"],
    button[kind="primary"],
    .stButton > button,
    .stDownloadButton > button,
    button {
        background: #1e293b !important;
        background-color: #1e293b !important;
        background-image: none !important;
        color: #f1f5f9 !important;
        border: 1px solid rgba(255, 255, 255, 0.15) !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        font-size: 0.9rem !important;
        padding: 0.55rem 1.25rem !important;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.4) !important;
        transition: all 0.2s ease-in-out !important;
    }

    div[data-testid="stButton"] > button:hover,
    div[data-testid="stDownloadButton"] > button:hover,
    button[kind="secondary"]:hover,
    button[kind="primary"]:hover,
    .stButton > button:hover,
    .stDownloadButton > button:hover,
    button:hover {
        background: #334155 !important;
        background-color: #334155 !important;
        background-image: none !important;
        color: #ffffff !important;
        border-color: rgba(255, 255, 255, 0.3) !important;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.5) !important;
        transform: translateY(-2px) !important;
    }

    /* Pros & Cons Pill Badges */
    .pro-badge {
        background: rgba(16, 185, 129, 0.12);
        border: 1px solid rgba(16, 185, 129, 0.3);
        color: #34d399;
        border-radius: 8px;
        padding: 0.6rem 0.9rem;
        margin-bottom: 0.6rem;
        font-size: 0.875rem;
        font-weight: 500;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }

    .con-badge {
        background: rgba(244, 63, 94, 0.12);
        border: 1px solid rgba(244, 63, 94, 0.3);
        color: #f87171;
        border-radius: 8px;
        padding: 0.6rem 0.9rem;
        margin-bottom: 0.6rem;
        font-size: 0.875rem;
        font-weight: 500;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }

    /* Glass Card Box */
    .glass-card {
        background: linear-gradient(135deg, rgba(30, 41, 59, 0.5) 0%, rgba(15, 23, 42, 0.7) 100%);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 14px;
        padding: 1.25rem;
        margin-bottom: 1.25rem;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.2);
    }

    /* Dataframe Table Styling */
    [data-testid="stDataFrame"] {
        border-radius: 12px;
        overflow: hidden;
        border: 1px solid rgba(255, 255, 255, 0.08);
    }

    /* Warning & Info Banners */
    .stAlert {
        border-radius: 12px !important;
        backdrop-filter: blur(10px);
    }

    /* Tabs Styling */
    button[data-baseweb="tab"] {
        font-weight: 600 !important;
        font-size: 0.95rem !important;
        padding: 0.75rem 1.25rem !important;
    }
    </style>
    """
    st.markdown(custom_css, unsafe_allow_html=True)


def render_hero_header(title: str, subtitle: str, icon: str = "📈"):
    """Renders a sleek, modern hero header banner."""
    html = f"""
    <div class="nifty-hero-header">
        <h1 class="nifty-hero-title">{icon} {title}</h1>
        <p class="nifty-hero-subtitle">{subtitle}</p>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def render_pro_item(text: str):
    """Renders a green pros badge item."""
    html = f'<div class="pro-badge"><span>✅</span> <span>{text}</span></div>'
    st.markdown(html, unsafe_allow_html=True)


def render_con_item(text: str):
    """Renders a red cons badge item."""
    html = f'<div class="con-badge"><span>⚠️</span> <span>{text}</span></div>'
    st.markdown(html, unsafe_allow_html=True)
