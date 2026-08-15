"""
portfolio_summary.py
=====================
Sprint 5, Day 35 — Portfolio Summary PDF.

One page per company, alphabetical by ticker. Each page: company
name, sector, top 6 KPIs (same family as the tearsheet/dashboard:
ROE, ROCE, Net Profit Margin, D/E, Revenue CAGR 5yr, FCF latest year),
with a trend indicator comparing the latest reported year to the
prior one.

TREND ARROW SEMANTICS: the spec says "up arrow if metric improved,
down arrow if declined, right arrow if flat within 2%". "Improved" is
direction-aware, not just "went up": for D/E, a DECREASE is an
improvement (less leverage), so the up/down mapping is inverted for
that one metric relative to the other five. Flat is defined as
|latest - prior| / |prior| <= 2%.

ARROW GLYPHS: plain ASCII ("^" / "v" / "-") rather than Unicode arrow
characters (e.g. U+2191) — the base-14 Helvetica font's WinAnsi
encoding used by reportlab's Canvas does not reliably cover the
Unicode arrow block, and this needs to render correctly across all
92 pages without a custom font embed.

"LATEST-COMPLETE" ROW: uses the same convention as tearsheet.py /
cashflow_intelligence.py / sector_report.py (dropna on
net_profit_margin_pct before picking a company's most recent rows) —
see cashflow_kpis.py's _sign() docstring for why a naive "sort by
year, take the last row" silently picks up interim BS-only filings.

Usage
-----
    python src/reports/portfolio_summary.py
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import BaseDocTemplate, Frame, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from tearsheet import clean_company_name  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("reports.portfolio_summary")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
PORTFOLIO_DIR = PROJECT_ROOT / "reports" / "portfolio"
PORTFOLIO_DIR.mkdir(parents=True, exist_ok=True)

NAVY = colors.HexColor("#0B2545")
GREEN = colors.HexColor("#1B7A3D")
RED = colors.HexColor("#B3261E")
GREY = colors.HexColor("#666666")
LIGHT_GREY = colors.HexColor("#F2F4F7")

FLAT_THRESHOLD_PCT = 2.0

# (column, display label, higher_is_better)
KPI_DEFS = [
    ("return_on_equity_pct", "ROE", True),
    ("return_on_capital_employed_pct", "ROCE", True),
    ("net_profit_margin_pct", "Net Profit Margin", True),
    ("debt_to_equity", "D/E", False),
    ("revenue_cagr_5yr", "Revenue CAGR 5yr", True),
    ("free_cash_flow_cr", "FCF (latest yr)", True),
]


def load_all_companies_latest_two(conn: sqlite3.Connection) -> pd.DataFrame:
    """Load all companies latest two."""
    ratios = pd.read_sql("SELECT * FROM financial_ratios", conn)
    complete = ratios.dropna(subset=["net_profit_margin_pct"]).sort_values("year")
    return complete.groupby("company_id", as_index=False).tail(2)


def trend_arrow(latest_val, prior_val, higher_is_better: bool):
    """Returns (glyph, color). None values -> flat/grey (can't compare)."""
    if latest_val is None or prior_val is None or pd.isna(latest_val) or pd.isna(prior_val):
        return "-", GREY
    if prior_val == 0:
        pct_change = 0.0 if latest_val == 0 else float("inf")
    else:
        pct_change = abs((latest_val - prior_val) / prior_val) * 100

    if pct_change <= FLAT_THRESHOLD_PCT:
        return "-", GREY

    went_up = latest_val > prior_val
    improved = went_up if higher_is_better else not went_up
    return ("^", GREEN) if improved else ("v", RED)


def build_kpi_rows(latest: pd.Series, prior: pd.Series) -> list[dict]:
    """Build kpi rows."""
    rows = []
    for col, label, higher_is_better in KPI_DEFS:
        latest_val = latest.get(col) if latest is not None else None
        prior_val = prior.get(col) if prior is not None else None
        glyph, color = trend_arrow(latest_val, prior_val, higher_is_better)

        suffix = "%" if ("pct" in col or "cagr" in col) else ("x" if col == "debt_to_equity" else " Cr")
        display = "N/A" if latest_val is None or pd.isna(latest_val) else (
            f"{latest_val:.1f}{suffix}" if suffix != " Cr" else f"{latest_val:,.0f}{suffix}"
        )
        rows.append({"label": label, "value": display, "glyph": glyph, "color": color})
    return rows


def build_portfolio_pdf(conn: sqlite3.Connection) -> Path:
    """Build portfolio pdf."""
    companies = pd.read_sql("SELECT id AS company_id, company_name FROM companies ORDER BY id", conn)
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn).set_index("company_id")["broad_sector"]
    latest_two = load_all_companies_latest_two(conn)

    out_path = PORTFOLIO_DIR / "portfolio_summary.pdf"
    doc = BaseDocTemplate(str(out_path), pagesize=A4,
                           leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm, bottomMargin=20 * mm)
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame])])

    title_style = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=16, textColor=NAVY, spaceAfter=2)
    sub_style = ParagraphStyle("sub", fontName="Helvetica", fontSize=10, textColor=GREY, spaceAfter=8)
    kpi_val_style = ParagraphStyle("kval", fontName="Helvetica-Bold", fontSize=13, textColor=NAVY)
    kpi_label_style = ParagraphStyle("klabel", fontName="Helvetica", fontSize=8, textColor=GREY)

    story = []
    n_companies = len(companies)
    for idx, row in companies.iterrows():
        company_id = row["company_id"]
        name = clean_company_name(row["company_name"])
        sector = sectors.get(company_id, "N/A")

        hist = latest_two[latest_two["company_id"] == company_id].sort_values("year")
        latest = hist.iloc[-1] if len(hist) >= 1 else None
        prior = hist.iloc[-2] if len(hist) >= 2 else None

        story.append(Paragraph(name, title_style))
        story.append(Paragraph(f"{company_id}  |  {sector}  |  Portfolio Summary", sub_style))
        story.append(Spacer(1, 4 * mm))

        kpi_rows = build_kpi_rows(latest, prior)
        table_rows = []
        for chunk_start in range(0, len(kpi_rows), 3):
            chunk = kpi_rows[chunk_start:chunk_start + 3]
            row_cells = []
            for kpi in chunk:
                glyph_style = ParagraphStyle("g", parent=kpi_val_style, textColor=kpi["color"])
                cell_html = f"{kpi['value']} <font color='#{kpi['color'].hexval()[2:]}'>{kpi['glyph']}</font><br/>" \
                            f"<font size=8 color='#666666'>{kpi['label']}</font>"
                row_cells.append(Paragraph(cell_html, kpi_val_style))
            while len(row_cells) < 3:
                row_cells.append(Paragraph("", kpi_val_style))
            table_rows.append(row_cells)

        tile_table = Table(table_rows, colWidths=[(doc.width) / 3] * 3, rowHeights=[22 * mm] * len(table_rows))
        tile_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GREY),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#DDDDDD")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.white),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(tile_table)

        year_note = f"Latest reported year: {latest['year']}" if latest is not None else "No data available"
        if prior is not None:
            year_note += f"  (vs {prior['year']})"
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph(year_note, ParagraphStyle("note", fontName="Helvetica-Oblique", fontSize=8, textColor=GREY)))

        if idx < n_companies - 1:
            story.append(PageBreak())

    doc.build(story)
    return out_path


def main():
    """Main."""
    conn = sqlite3.connect(DB_PATH)
    try:
        path = build_portfolio_pdf(conn)
    finally:
        conn.close()
    logger.info("Wrote %s (%.1f KB)", path, path.stat().st_size / 1024)


if __name__ == "__main__":
    main()
