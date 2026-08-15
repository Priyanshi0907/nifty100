"""
export_screener_xlsx.py
=========================
Sprint 3, Day 17 — output/screener_output.xlsx generator.

One sheet per preset (6 total), 20 KPI columns + identifier columns,
sorted by screener_composite_score descending, with colour-coded cells
for the metric(s) each preset actually filters on.

DESIGN NOTE ON COLOUR-CODING: each sheet contains only the companies
that PASSED that preset's filters (this is what makes the "6 preset
screeners each return between 5 and 50 companies" exit criterion
checkable against the workbook itself). Because every row in a sheet
has, by construction, already passed every one of that preset's filter
criteria, the criteria columns are always green — that's the visual
confirmation of *why* each company qualified, not a pass/fail
scoreboard across the whole universe. The red-fill logic is still
implemented (and defensively applied to any NaN/edge case) for
correctness and for reuse if this module is later adapted to show the
full universe with pass/fail highlighting instead.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import load_config, run_all_presets  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

GREEN_FILL = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
RED_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
HEADER_FILL = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)

# 20 KPI columns (identifier columns company_id/company_name/broad_sector
# are shown separately and not counted toward this 20).
KPI_COLUMNS = [
    "screener_composite_score",
    "return_on_equity_pct",
    "return_on_capital_employed_pct",
    "net_profit_margin_pct",
    "operating_profit_margin_pct",
    "debt_to_equity",
    "interest_coverage",
    "icr_label",
    "free_cash_flow_cr",
    "fcf_conversion_pct",
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
    "eps_cagr_5yr",
    "pe_ratio",
    "pb_ratio",
    "dividend_yield_pct",
    "dividend_payout_ratio_pct",
    "market_cap_crore",
    "sales",
    "asset_turnover",
]
ID_COLUMNS = ["company_id", "company_name", "broad_sector"]
ALL_COLUMNS = ID_COLUMNS + KPI_COLUMNS

# Which KPI column(s) are the filter-criteria columns for each preset —
# these get the green/red pass/fail colour treatment. Everything else
# is left unfilled.
PRESET_CRITERIA_COLUMNS = {
    "quality_compounder": {
        "return_on_equity_pct": ("min", 15),
        "debt_to_equity": ("max", 1.0),
        "free_cash_flow_cr": ("min", 0),
        "revenue_cagr_5yr": ("min", 10),
    },
    "value_pick": {
        "pe_ratio": ("max", 35),
        "pb_ratio": ("max", 5.0),
        "debt_to_equity": ("max", 2.0),
        "dividend_yield_pct": ("min", 1),
    },
    "growth_accelerator": {
        "pat_cagr_5yr": ("min", 20),
        "revenue_cagr_5yr": ("min", 15),
        "debt_to_equity": ("max", 2.0),
    },
    "dividend_champion": {
        "dividend_yield_pct": ("min", 2),
        "dividend_payout_ratio_pct": ("max", 80),
        "free_cash_flow_cr": ("min", 0),
    },
    "debt_free_blue_chip": {
        "debt_to_equity": ("eq", 0),
        "return_on_equity_pct": ("min", 12),
        "sales": ("min", 5000),
    },
    "turnaround_watch": {
        "revenue_cagr_3yr": ("min", 10),
        "free_cash_flow_cr": ("min", 0),
    },
}


def _passes(value, direction, threshold, is_financials, skip_financials_cols=("debt_to_equity",), col=None) -> bool:
    if pd.isna(value):
        return False
    if col in skip_financials_cols and is_financials:
        return True
    if direction == "min":
        return value >= threshold
    if direction == "max":
        return value <= threshold
    if direction == "eq":
        return value == threshold
    return False


def write_preset_sheet(wb: Workbook, preset_key: str, display_name: str, df: pd.DataFrame):
    """Write preset sheet."""
    ws = wb.create_sheet(title=display_name[:31])  # Excel sheet name limit

    display_cols = ALL_COLUMNS.copy()
    if preset_key == "turnaround_watch" and "revenue_cagr_3yr" not in display_cols:
        display_cols.insert(display_cols.index("revenue_cagr_5yr"), "revenue_cagr_3yr")

    # Header row
    for col_idx, col_name in enumerate(display_cols, start=1):
        cell = ws.cell(row=1, column=col_idx, value=col_name)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT

    criteria = PRESET_CRITERIA_COLUMNS[preset_key]

    for row_idx, (_, row) in enumerate(df.iterrows(), start=2):
        is_financials = row.get("broad_sector") == "Financials"
        for col_idx, col_name in enumerate(display_cols, start=1):
            value = row.get(col_name)
            if pd.isna(value):
                value = None
            elif isinstance(value, float):
                value = round(value, 4)
            cell = ws.cell(row=row_idx, column=col_idx, value=value)

            if col_name in criteria:
                direction, threshold = criteria[col_name]
                ok = _passes(row.get(col_name), direction, threshold, is_financials, col=col_name)
                cell.fill = GREEN_FILL if ok else RED_FILL

    # Auto-width (approximate)
    for col_idx, col_name in enumerate(display_cols, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = max(14, len(col_name) + 2)

    ws.freeze_panes = "A2"


def main():
    """Main."""
    config = load_config()
    results = run_all_presets()

    wb = Workbook()
    wb.remove(wb.active)  # drop default sheet

    for preset_key, df in results.items():
        display_name = config["presets"][preset_key]["display_name"]
        write_preset_sheet(wb, preset_key, display_name, df)
        print(f"{preset_key} ({display_name}): {len(df)} companies -> sheet written")

    path = OUTPUT_DIR / "screener_output.xlsx"
    wb.save(path)
    print(f"\nWrote {path} — {len(wb.sheetnames)} sheets")


if __name__ == "__main__":
    main()
