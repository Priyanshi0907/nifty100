"""
peers.py
=========
Sprint 6, Day 40 — peer endpoints.

    GET /api/v1/peers/{group_name}
    GET /api/v1/companies/{ticker}/peers/compare

Reuses src/analytics/peer.py (Sprint 3, Day 18 percentile engine) and
src/analytics/radar_charts.py (Sprint 3, Day 19 8-axis radar metrics)
so the API's numbers match peer_comparison.xlsx and the radar chart
PNGs exactly.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "analytics"))
from api_db import get_db, rows_to_dicts
from radar_charts import AXIS_KEYS, AXIS_LABELS, build_radar_metrics

router = APIRouter(tags=["peers"])


@router.get("/peers/{group_name}")
def get_peer_group(group_name: str, conn: sqlite3.Connection = Depends(get_db)) -> dict:
    """Get peer group."""
    members = rows_to_dicts(
        conn.execute(
            "SELECT company_id, is_benchmark FROM peer_groups WHERE peer_group_name = ?", (group_name,)
        ).fetchall()
    )
    if not members:
        known = rows_to_dicts(conn.execute("SELECT DISTINCT peer_group_name FROM peer_groups").fetchall())
        known_names = sorted(r["peer_group_name"] for r in known)
        raise HTTPException(
            status_code=404, detail=f"Unknown peer group '{group_name}'. Known groups: {known_names}"
        )

    percentiles = rows_to_dicts(
        conn.execute(
            "SELECT company_id, metric, value, percentile_rank, year "
            "FROM peer_percentiles WHERE peer_group_name = ?",
            (group_name,),
        ).fetchall()
    )
    by_company: dict[str, list[dict]] = {}
    for row in percentiles:
        by_company.setdefault(row["company_id"], []).append(
            {
                "metric": row["metric"],
                "value": row["value"],
                "percentile_rank": row["percentile_rank"],
                "year": row["year"],
            }
        )

    companies_out = []
    for m in members:
        cid = m["company_id"]
        companies_out.append(
            {
                "company_id": cid,
                "is_benchmark": bool(m["is_benchmark"]),
                "percentiles": by_company.get(cid, []),
            }
        )

    return {"peer_group_name": group_name, "company_count": len(companies_out), "companies": companies_out}


@router.get("/companies/{ticker}/peers/compare")
def compare_to_peers(ticker: str, conn: sqlite3.Connection = Depends(get_db)) -> dict:
    """Compare to peers."""
    exists = conn.execute("SELECT 1 FROM companies WHERE id = ?", (ticker,)).fetchone()
    if exists is None:
        raise HTTPException(status_code=404, detail=f"Company '{ticker}' not found")

    radar_metrics = build_radar_metrics(conn)
    row = radar_metrics[radar_metrics["company_id"] == ticker]
    if row.empty:
        raise HTTPException(status_code=404, detail=f"No financial_ratios data available for '{ticker}'")

    company_values = row.iloc[0][AXIS_KEYS].to_dict()

    group_row = conn.execute("SELECT peer_group_name FROM peer_groups WHERE company_id = ?", (ticker,)).fetchone()

    if group_row is None:
        # Day 18 spec: companies with no peer group assignment get this
        # exact message rather than an error.
        universe_avg = radar_metrics[AXIS_KEYS].mean(numeric_only=True).to_dict()
        return {
            "company_id": ticker,
            "axes": AXIS_LABELS,
            "company_values": company_values,
            "reference_values": universe_avg,
            "reference_label": "Nifty 100 avg",
            "peer_group_name": None,
            "benchmark_company": None,
            "message": "No peer group assigned",
        }

    group_name = group_row["peer_group_name"]
    members = rows_to_dicts(
        conn.execute(
            "SELECT company_id, is_benchmark FROM peer_groups WHERE peer_group_name = ?", (group_name,)
        ).fetchall()
    )
    member_ids = [m["company_id"] for m in members]
    benchmark = next((m["company_id"] for m in members if m["is_benchmark"]), None)

    group_metrics = radar_metrics[radar_metrics["company_id"].isin(member_ids)]
    peer_avg = group_metrics[AXIS_KEYS].mean(numeric_only=True).to_dict()

    return {
        "company_id": ticker,
        "axes": AXIS_LABELS,
        "company_values": company_values,
        "reference_values": peer_avg,
        "reference_label": f"{group_name} avg",
        "peer_group_name": group_name,
        "benchmark_company": benchmark,
        "message": None,
    }
