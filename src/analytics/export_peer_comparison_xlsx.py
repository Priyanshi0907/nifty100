"""
export_peer_comparison_xlsx.py
=================================
Sprint 3, Day 20 — output/peer_comparison.xlsx generator.

11 sheets (one per peer group). Each sheet: company_id, company_name,
+ the 10 ranked metrics (value + percentile_rank interleaved) = 20
metric-related columns as the spec requests, colour-coded by
percentile band, benchmark company row highlighted gold, and a summary
row at the bottom showing the peer-group median for each metric.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from peer import METRICS  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

GREEN_FILL = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
YELLOW_FILL = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
RED_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
GOLD_FILL = PatternFill(start_color="FFD966", end_color="FFD966", fill_type="solid")
HEADER_FILL = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)
SUMMARY_FONT = Font(bold=True, italic=True)
SUMMARY_FILL = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid")

METRIC_NAMES = [m for m, _ in METRICS]


def _percentile_fill(pct):
    if pct is None or pd.isna(pct):
        return None
    if pct >= 0.75:
        return GREEN_FILL
    if pct <= 0.25:
        return RED_FILL
    return YELLOW_FILL


def build_sheet_data(conn, group_name: str):
    """Build sheet data."""
    pg = pd.read_sql(
        "SELECT company_id, is_benchmark FROM peer_groups WHERE peer_group_name = ?",
        conn, params=(group_name,),
    )
    companies = pd.read_sql("SELECT id, company_name FROM companies", conn)
    pg = pg.merge(companies, left_on="company_id", right_on="id", how="left")

    pct = pd.read_sql(
        "SELECT company_id, metric, value, percentile_rank FROM peer_percentiles WHERE peer_group_name = ?",
        conn, params=(group_name,),
    )
    wide_value = pct.pivot(index="company_id", columns="metric", values="value")
    wide_pct = pct.pivot(index="company_id", columns="metric", values="percentile_rank")
    wide_pct.columns = [f"{c}_percentile" for c in wide_pct.columns]

    merged = pg.merge(wide_value, on="company_id", how="left").merge(wide_pct, on="company_id", how="left")

    benchmark_id = pg.loc[pg["is_benchmark"] == 1, "company_id"]
    benchmark_id = benchmark_id.iloc[0] if not benchmark_id.empty else None

    return merged, benchmark_id


def write_group_sheet(wb: Workbook, group_name: str, df: pd.DataFrame, benchmark_id: str):
    """Write group sheet."""
    ws = wb.create_sheet(title=group_name[:31])

    value_cols = METRIC_NAMES
    pct_cols = [f"{m}_percentile" for m in METRIC_NAMES]
    metric_cols = []
    for v, p in zip(value_cols, pct_cols):
        metric_cols.extend([v, p])

    header = ["company_id", "company_name"] + metric_cols
    for col_idx, name in enumerate(header, start=1):
        cell = ws.cell(row=1, column=col_idx, value=name)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT

    row_idx = 2
    for _, row in df.iterrows():
        is_bench = row["company_id"] == benchmark_id
        for col_idx, name in enumerate(header, start=1):
            val = row.get(name)
            if pd.isna(val):
                val = None
            elif isinstance(val, float):
                val = round(val, 4)
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            if is_bench:
                cell.fill = GOLD_FILL
            elif name in pct_cols:
                fill = _percentile_fill(row.get(name))
                if fill:
                    cell.fill = fill
        row_idx += 1

    ws.cell(row=row_idx, column=1, value="MEDIAN").font = SUMMARY_FONT
    ws.cell(row=row_idx, column=1).fill = SUMMARY_FILL
    ws.cell(row=row_idx, column=2, value="").fill = SUMMARY_FILL
    for col_idx, name in enumerate(header, start=1):
        if col_idx <= 2:
            continue
        cell = ws.cell(row=row_idx, column=col_idx)
        cell.fill = SUMMARY_FILL
        cell.font = SUMMARY_FONT
        if name in value_cols:
            median_val = df[name].median()
            cell.value = round(median_val, 4) if pd.notna(median_val) else None

    for col_idx, name in enumerate(header, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = max(16, len(name) + 2)
    ws.freeze_panes = "A2"


def main():
    """Main."""
    conn = sqlite3.connect(DB_PATH)
    try:
        groups = pd.read_sql("SELECT DISTINCT peer_group_name FROM peer_groups ORDER BY peer_group_name", conn)[
            "peer_group_name"
        ].tolist()

        wb = Workbook()
        wb.remove(wb.active)

        for group_name in groups:
            df, benchmark_id = build_sheet_data(conn, group_name)
            write_group_sheet(wb, group_name, df, benchmark_id)
            print(f"{group_name}: {len(df)} companies, benchmark={benchmark_id}")

        path = OUTPUT_DIR / "peer_comparison.xlsx"
        wb.save(path)
        print(f"\nWrote {path} — {len(wb.sheetnames)} sheets (expected 11)")
        if len(wb.sheetnames) != 11:
            print("EXIT CRITERION FAILED: expected exactly 11 sheets")
        else:
            print("EXIT CRITERION MET: exactly 11 sheets")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
