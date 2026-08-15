"""
portfolio.py
=============
Sprint 6, Day 40 — GET /api/v1/portfolio/stats

Returns the P10-P90 percentile table for 10 core KPIs across all 92
companies. Reuses src/analytics/clustering.py's compute_portfolio_stats
(Day 37) so the API result matches output/portfolio_stats.csv exactly.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "analytics"))
from api_db import get_db
from clustering import compute_portfolio_stats

router = APIRouter(tags=["portfolio"])


@router.get("/portfolio/stats")
def get_portfolio_stats(conn: sqlite3.Connection = Depends(get_db)) -> list[dict]:
    """Get portfolio stats."""
    ratios = pd.read_sql("SELECT * FROM financial_ratios", conn)
    stats = compute_portfolio_stats(ratios)
    return stats.to_dict(orient="records")
