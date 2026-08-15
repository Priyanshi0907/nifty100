"""
peer.py
========
Sprint 3, Day 18 — Peer Percentile Rankings.

Loads peer_groups (from SQLite, originally peer_groups.xlsx) and
computes PERCENT_RANK for 10 metrics within each of the 11 peer
groups. Writes the results to a `peer_percentiles` table:
    company_id, peer_group_name, metric, value, percentile_rank, year

D/E is inverted (1 - PERCENT_RANK) so that a LOWER D/E produces a
HIGHER percentile rank (consistent with "lower leverage = better").
All other 9 metrics use standard ascending PERCENT_RANK (higher value
= higher percentile).

For a company not in ANY peer group, get_company_peer_percentiles()
returns a friendly "No peer group assigned" message rather than
raising — this does not apply to the batch population below, which
only ever processes companies that a peer_groups.xlsx row identifies.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("analytics.peer")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"

# 10 metrics to rank, per the Sprint 3 spec. `invert=True` means lower
# raw value = higher percentile rank (used only for D/E).
METRICS = [
    ("return_on_equity_pct", False),
    ("return_on_capital_employed_pct", False),
    ("net_profit_margin_pct", False),
    ("debt_to_equity", True),
    ("free_cash_flow_cr", False),
    ("pat_cagr_5yr", False),
    ("revenue_cagr_5yr", False),
    ("eps_cagr_5yr", False),
    ("interest_coverage", False),
    ("asset_turnover", False),
]

PEER_PERCENTILES_SCHEMA = """
CREATE TABLE IF NOT EXISTS peer_percentiles (
    id                INTEGER PRIMARY KEY,
    company_id        TEXT NOT NULL,
    peer_group_name   TEXT NOT NULL,
    metric            TEXT NOT NULL,
    value             REAL,
    percentile_rank   REAL,
    year              TEXT,
    UNIQUE (company_id, peer_group_name, metric),
    FOREIGN KEY (company_id) REFERENCES companies(id)
);
"""


def _percent_rank(series: pd.Series) -> pd.Series:
    """
    SQL-style PERCENT_RANK: (rank - 1) / (n - 1), ascending, 0..1.
    A single-member group (n=1) gets percentile 1.0 (top of a group of
    one is still the top). NaN values stay NaN (no artificial rank).
    """
    n = series.notna().sum()
    if n <= 1:
        return series.apply(lambda v: 1.0 if pd.notna(v) else None)
    ranks = series.rank(method="min", ascending=True)
    return (ranks - 1) / (n - 1)


def compute_peer_percentiles(conn: sqlite3.Connection) -> pd.DataFrame:
    """Compute peer percentiles."""
    peer_groups = pd.read_sql("SELECT * FROM peer_groups", conn)
    fr = pd.read_sql("SELECT * FROM financial_ratios", conn)

    fr_latest = (
        fr.dropna(subset=["net_profit_margin_pct"])
        .sort_values("year")
        .groupby("company_id", as_index=False)
        .tail(1)
    )

    merged = peer_groups.merge(fr_latest, on="company_id", how="left")

    records = []
    for group_name, grp in merged.groupby("peer_group_name"):
        for metric, invert in METRICS:
            values = grp[metric] if metric in grp.columns else pd.Series([None] * len(grp))
            pct_rank = _percent_rank(values)
            if invert:
                pct_rank = pct_rank.apply(lambda v: (1 - v) if pd.notna(v) else None)
            for idx, row in grp.iterrows():
                records.append({
                    "company_id": row["company_id"],
                    "peer_group_name": group_name,
                    "metric": metric,
                    "value": row.get(metric),
                    "percentile_rank": pct_rank.loc[idx],
                    "year": row.get("year"),
                })

    return pd.DataFrame(records)


def write_to_sqlite(conn: sqlite3.Connection, df: pd.DataFrame):
    """Write to sqlite."""
    conn.executescript(PEER_PERCENTILES_SCHEMA)
    conn.execute("DELETE FROM peer_percentiles")
    df.to_sql("peer_percentiles", conn, if_exists="append", index=False)
    conn.commit()
    logger.info("Wrote peer_percentiles: %d rows", len(df))


def get_company_peer_percentiles(conn: sqlite3.Connection, company_id: str):
    """
    Returns a DataFrame of this company's peer percentile ranks, or the
    string "No peer group assigned" if the company isn't in any peer
    group — this NEVER raises, per the Day 18 spec.
    """
    df = pd.read_sql(
        "SELECT * FROM peer_percentiles WHERE company_id = ?", conn, params=(company_id,)
    )
    if df.empty:
        return "No peer group assigned"
    return df


def main():
    """Main."""
    conn = sqlite3.connect(DB_PATH)
    try:
        df = compute_peer_percentiles(conn)
        write_to_sqlite(conn, df)

        n_groups = df["peer_group_name"].nunique()
        n_companies = df["company_id"].nunique()
        logger.info("Peer groups covered: %d (expected 11)", n_groups)
        logger.info("Companies covered: %d", n_companies)
        if n_groups == 11:
            logger.info("EXIT CRITERION MET: all 11 peer groups have percentile data.")
        else:
            logger.error("EXIT CRITERION FAILED: expected 11 peer groups, got %d", n_groups)

        sample_unassigned = pd.read_sql(
            "SELECT id FROM companies WHERE id NOT IN (SELECT DISTINCT company_id FROM peer_groups) LIMIT 1",
            conn,
        )
        if not sample_unassigned.empty:
            test_id = sample_unassigned.iloc[0]["id"]
            result = get_company_peer_percentiles(conn, test_id)
            logger.info("Spot-check unassigned company %s -> %r", test_id, result)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
