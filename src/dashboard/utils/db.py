"""
db.py
======
Sprint 4, Day 22 — shared, cached data loader for the Streamlit dashboard.

Every function is decorated with @st.cache_data(ttl=600) per the spec.
Design principle: these functions do ONLY data retrieval and light
shaping (joins, filtering) — no st.* rendering calls — so they are
directly unit-testable with plain pytest (see tests/dashboard/) without
needing a Streamlit script-run context, and reusable by both the
Streamlit pages and any automated test harness (AppTest or otherwise).

All functions are None/empty-safe: an unknown ticker, an empty peer
group, or missing metric returns an empty DataFrame or None rather
than raising, so calling code can render a friendly "not found"
message instead of crashing (Day 23 / Day 27 requirement).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"


def _connect() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


@st.cache_data(ttl=600)
def get_companies() -> pd.DataFrame:
    """All 92 companies, joined with sector info."""
    conn = _connect()
    try:
        df = pd.read_sql(
            """
            SELECT c.id, c.company_name, c.about_company, c.website, c.face_value,
                   c.book_value, c.roce_percentage, c.roe_percentage,
                   s.broad_sector, s.sub_sector, s.index_weight_pct, s.market_cap_category
            FROM companies c
            LEFT JOIN sectors s ON c.id = s.company_id
            ORDER BY c.id
            """,
            conn,
        )
    finally:
        conn.close()
    return df


@st.cache_data(ttl=600)
def get_ratios(ticker: str, year: str | None = None) -> pd.DataFrame:
    """financial_ratios rows for one company, optionally filtered to a single year."""
    conn = _connect()
    try:
        if year:
            df = pd.read_sql(
                "SELECT * FROM financial_ratios WHERE company_id = ? AND year = ? ORDER BY year",
                conn, params=(ticker, year),
            )
        else:
            df = pd.read_sql(
                "SELECT * FROM financial_ratios WHERE company_id = ? ORDER BY year",
                conn, params=(ticker,),
            )
    finally:
        conn.close()
    return df


@st.cache_data(ttl=600)
def get_pl(ticker: str) -> pd.DataFrame:
    """Get pl."""
    conn = _connect()
    try:
        df = pd.read_sql(
            "SELECT * FROM profitandloss WHERE company_id = ? ORDER BY year", conn, params=(ticker,)
        )
    finally:
        conn.close()
    return df


@st.cache_data(ttl=600)
def get_bs(ticker: str) -> pd.DataFrame:
    """Get bs."""
    conn = _connect()
    try:
        df = pd.read_sql(
            "SELECT * FROM balancesheet WHERE company_id = ? ORDER BY year", conn, params=(ticker,)
        )
    finally:
        conn.close()
    return df


@st.cache_data(ttl=600)
def get_cf(ticker: str) -> pd.DataFrame:
    """Get cf."""
    conn = _connect()
    try:
        df = pd.read_sql(
            "SELECT * FROM cashflow WHERE company_id = ? ORDER BY year", conn, params=(ticker,)
        )
    finally:
        conn.close()
    return df


@st.cache_data(ttl=600)
def get_sectors() -> pd.DataFrame:
    """Get sectors."""
    conn = _connect()
    try:
        df = pd.read_sql("SELECT * FROM sectors ORDER BY broad_sector, company_id", conn)
    finally:
        conn.close()
    return df


@st.cache_data(ttl=600)
def get_peer_groups() -> list:
    """List of all 11 peer group names, alphabetically sorted."""
    conn = _connect()
    try:
        names = pd.read_sql(
            "SELECT DISTINCT peer_group_name FROM peer_groups ORDER BY peer_group_name", conn
        )["peer_group_name"].tolist()
    finally:
        conn.close()
    return names


@st.cache_data(ttl=600)
def get_peers(group_name: str) -> pd.DataFrame:
    """
    All companies in a peer group, with their latest-complete financial_ratios
    row and percentile ranks attached. Returns an empty DataFrame (not
    None, not an exception) if the group name doesn't exist.
    """
    conn = _connect()
    try:
        members = pd.read_sql(
            "SELECT company_id, is_benchmark FROM peer_groups WHERE peer_group_name = ?",
            conn, params=(group_name,),
        )
        if members.empty:
            return pd.DataFrame()

        companies = pd.read_sql("SELECT id, company_name FROM companies", conn)
        members = members.merge(companies, left_on="company_id", right_on="id", how="left")

        fr = pd.read_sql("SELECT * FROM financial_ratios", conn)
        fr_latest = (
            fr.dropna(subset=["net_profit_margin_pct"])
            .sort_values("year")
            .groupby("company_id", as_index=False)
            .tail(1)
        )
        members = members.merge(fr_latest, on="company_id", how="left")

        pct = pd.read_sql(
            "SELECT company_id, metric, percentile_rank FROM peer_percentiles WHERE peer_group_name = ?",
            conn, params=(group_name,),
        )
        pct_wide = pct.pivot(index="company_id", columns="metric", values="percentile_rank")
        pct_wide.columns = [f"{c}_percentile" for c in pct_wide.columns]
        members = members.merge(pct_wide, on="company_id", how="left")
    finally:
        conn.close()
    return members


@st.cache_data(ttl=600)
def get_valuation(ticker: str) -> pd.DataFrame:
    """market_cap rows for one company (all available years)."""
    conn = _connect()
    try:
        df = pd.read_sql(
            "SELECT * FROM market_cap WHERE company_id = ? ORDER BY year", conn, params=(ticker,)
        )
    finally:
        conn.close()
    return df


@st.cache_data(ttl=600)
def get_pros_cons(ticker: str) -> pd.DataFrame:
    """Get pros cons."""
    path = PROJECT_ROOT / "output" / "pros_cons_generated.csv"
    if path.exists():
        df = pd.read_csv(path)
        df_comp = df[df["company_id"] == ticker]
        if not df_comp.empty:
            pros = df_comp[df_comp["type"] == "pro"]["text"].tolist()
            cons = df_comp[df_comp["type"] == "con"]["text"].tolist()
            max_len = max(len(pros), len(cons))
            if max_len > 0:
                pros_padded = pros + [None] * (max_len - len(pros))
                cons_padded = cons + [None] * (max_len - len(cons))
                return pd.DataFrame({"pros": pros_padded, "cons": cons_padded})

    conn = _connect()
    try:
        df = pd.read_sql(
            "SELECT pros, cons FROM prosandcons WHERE company_id = ?", conn, params=(ticker,)
        )
    finally:
        conn.close()
    return df


@st.cache_data(ttl=600)
def get_documents(ticker: str) -> pd.DataFrame:
    """Get documents."""
    conn = _connect()
    try:
        df = pd.read_sql(
            "SELECT year, annual_report FROM documents WHERE company_id = ? ORDER BY year DESC",
            conn, params=(ticker,),
        )
    finally:
        conn.close()
    return df


@st.cache_data(ttl=600)
def get_capital_allocation() -> pd.DataFrame:
    """Reads output/capital_allocation.csv (Sprint 2 deliverable)."""
    path = PROJECT_ROOT / "output" / "capital_allocation.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


@st.cache_data(ttl=600)
def search_companies(query: str) -> pd.DataFrame:
    """
    Case-insensitive substring search across ticker and company name.
    Returns an empty DataFrame (not an exception) for no matches.
    """
    if not query:
        return pd.DataFrame()
    companies = get_companies()
    q = query.strip().upper()
    mask = companies["id"].str.upper().str.contains(q, na=False) | companies[
        "company_name"
    ].str.upper().str.contains(q, na=False)
    return companies[mask]
