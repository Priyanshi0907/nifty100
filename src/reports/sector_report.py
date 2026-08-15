"""
sector_report.py
=================
Sprint 5, Day 34 — Batch Sector Report Generation.

Generates one PDF per sector: a summary page (median KPIs across the
sector) followed by a table listing every company in that sector with
8 metrics each.

SECTOR GROUPING CHOICE: the spec says "11 PDFs" without naming the
grouping. Two candidate groupings exist in the database:
  - sectors.broad_sector: 10 distinct values, covers all 92 companies.
  - peer_groups.peer_group_name (Sprint 3): 11 distinct values, but
    by design only covers 56 of 92 companies (36 companies have no
    peer group — see radar_charts.py / peer.py, Sprint 3).
A sector report whose stated purpose is "list of all companies in
sector" is a worse deliverable if it silently omits 39% of the
universe. We use broad_sector (10 PDFs, full 92-company coverage)
rather than literally chase the "11" count at the cost of completeness
— the same transparent-deviation approach used for the "10 tables"
(Sprint 1) and "14 DQ rules" (Sprint 3) spec/reality mismatches. This
is logged here and in the Sprint 5 retro.

8 METRICS CHOICE: ROE, ROCE, Net Profit Margin, D/E, Revenue CAGR 5yr,
PAT CAGR 5yr, Interest Coverage, FCF — the same metric family already
used for peer ranking in peer.py (Sprint 3), so a company's numbers
are directly comparable between its peer_comparison.xlsx sheet (if it
has one) and its sector report.

Usage
-----
    python src/reports/sector_report.py
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Table, TableStyle

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("reports.sector_report")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
SECTOR_DIR = PROJECT_ROOT / "reports" / "sector"
SECTOR_DIR.mkdir(parents=True, exist_ok=True)

NAVY = colors.HexColor("#0B2545")
LIGHT_GREY = colors.HexColor("#F2F4F7")
WHITE = colors.white

PAGE_SIZE = landscape(A4)

METRIC_COLS = [
    ("return_on_equity_pct", "ROE %"),
    ("return_on_capital_employed_pct", "ROCE %"),
    ("net_profit_margin_pct", "NPM %"),
    ("debt_to_equity", "D/E"),
    ("revenue_cagr_5yr", "Rev CAGR 5y %"),
    ("pat_cagr_5yr", "PAT CAGR 5y %"),
    ("interest_coverage", "ICR"),
    ("free_cash_flow_cr", "FCF (Cr)"),
]


def load_latest_ratios(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    "Latest-complete" row per company — see peer.py / dashboard/utils/db.py
    (Sprint 3/4) and tearsheet.py's load_company_bundle: dropna on
    net_profit_margin_pct first, so an interim BS-only period with no
    real P&L-derived data is never picked as the "latest" row.
    """
    ratios = pd.read_sql("SELECT * FROM financial_ratios", conn)
    return ratios.dropna(subset=["net_profit_margin_pct"]).sort_values("year").groupby("company_id", as_index=False).tail(1)


def build_sector_frame(conn: sqlite3.Connection) -> pd.DataFrame:
    """Build sector frame."""
    companies = pd.read_sql("SELECT id AS company_id, company_name FROM companies", conn)
    sectors = pd.read_sql("SELECT company_id, broad_sector, sub_sector FROM sectors", conn)
    latest_ratios = load_latest_ratios(conn)

    df = companies.merge(sectors, on="company_id", how="left").merge(latest_ratios, on="company_id", how="left")
    from tearsheet import clean_company_name  # reuse the same name sanitiser
    df["company_name"] = df["company_name"].apply(clean_company_name)
    return df


def _fmt(val, suffix="", nd=1):
    if val is None or pd.isna(val):
        return "N/A"
    return f"{val:.{nd}f}{suffix}"


def sector_summary_tiles(sector_df: pd.DataFrame) -> list[tuple[str, str]]:
    """Sector summary tiles."""
    tiles = []
    for col, label in METRIC_COLS:
        median = sector_df[col].median(skipna=True)
        suffix = "%" if "pct" in col or "cagr" in col else ("x" if col == "debt_to_equity" else ("" if col == "interest_coverage" else " Cr" if "cr" in col else ""))
        tiles.append((f"Median {label}", _fmt(median, suffix=suffix.strip() and (" " + suffix.strip()) or "")))
    return tiles


def build_company_table(sector_df: pd.DataFrame) -> Table:
    """Build company table."""
    styles = ParagraphStyle("cell", fontName="Helvetica", fontSize=7.5, leading=9)
    header_style = ParagraphStyle("header", fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=WHITE)

    header = [Paragraph("Company", header_style), Paragraph("Ticker", header_style)] + \
              [Paragraph(label, header_style) for _, label in METRIC_COLS]

    rows = [header]
    for _, r in sector_df.sort_values("company_name").iterrows():
        row = [Paragraph(str(r["company_name"]), styles), Paragraph(str(r["company_id"]), styles)]
        for col, _ in METRIC_COLS:
            suffix = "%" if ("pct" in col or "cagr" in col) else ("x" if col == "debt_to_equity" else "")
            row.append(Paragraph(_fmt(r.get(col), suffix=suffix), styles))
        rows.append(row)

    n_metric_cols = len(METRIC_COLS)
    avail_w = PAGE_SIZE[0] - 30 * mm
    name_w = avail_w * 0.22
    ticker_w = avail_w * 0.08
    metric_w = (avail_w - name_w - ticker_w) / n_metric_cols
    col_widths = [name_w, ticker_w] + [metric_w] * n_metric_cols

    table = Table(rows, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("BACKGROUND", (0, 1), (-1, -1), WHITE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_GREY]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return table


def generate_sector_report(conn: sqlite3.Connection, broad_sector: str, sector_df: pd.DataFrame) -> Path:
    """Generate sector report."""
    safe_name = broad_sector.replace(" ", "_").replace("&", "and")
    out_path = SECTOR_DIR / f"{safe_name}_report.pdf"

    doc = BaseDocTemplate(str(out_path), pagesize=PAGE_SIZE,
                           leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame])])

    story = []
    title_style = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=18, textColor=NAVY, spaceAfter=4)
    sub_style = ParagraphStyle("sub", fontName="Helvetica", fontSize=10, textColor=colors.HexColor("#444444"), spaceAfter=10)
    story.append(Paragraph(f"{broad_sector} — Sector Report", title_style))
    story.append(Paragraph(f"{len(sector_df)} companies  |  Nifty 100 Financial Intelligence Platform", sub_style))

    tiles = sector_summary_tiles(sector_df)
    tile_rows = [tiles[i:i + 4] for i in range(0, len(tiles), 4)]
    tile_style = ParagraphStyle("tile_val", fontName="Helvetica-Bold", fontSize=11, textColor=NAVY)
    tile_table_rows = []
    for row in tile_rows:
        vals = [Paragraph(f"{v}<br/><font size=7 color='#555555'>{lbl}</font>", tile_style) for lbl, v in row]
        while len(vals) < 4:
            vals.append(Paragraph("", tile_style))
        tile_table_rows.append(vals)
    tile_table = Table(tile_table_rows, colWidths=[(PAGE_SIZE[0] - 30 * mm) / 4] * 4)
    tile_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GREY),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#DDDDDD")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, WHITE),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(tile_table)
    story.append(Spacer(1, 8 * mm))

    story.append(Paragraph("Companies in this sector", ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, textColor=NAVY, spaceAfter=4)))
    story.append(build_company_table(sector_df))

    doc.build(story)
    return out_path


def main():
    """Main."""
    conn = sqlite3.connect(DB_PATH)
    try:
        df = build_sector_frame(conn)
        sectors = sorted(df["broad_sector"].dropna().unique())
        logger.info("Generating sector reports for %d sectors (broad_sector grouping — see module docstring)", len(sectors))

        for sector in sectors:
            sector_df = df[df["broad_sector"] == sector]
            path = generate_sector_report(conn, sector, sector_df)
            logger.info("Generated %s (%d companies, %.1f KB)", path.name, len(sector_df), path.stat().st_size / 1024)

        n_pdfs = len(list(SECTOR_DIR.glob("*.pdf")))
        logger.info("Sector PDFs on disk: %d", n_pdfs)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
