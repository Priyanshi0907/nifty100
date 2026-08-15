"""
tearsheet.py
============
Sprint 5, Day 33/34 — 2-page company tearsheet PDF using ReportLab.

Page 1: navy header bar (company + ticker) -> 6 KPI tiles (2x3) ->
        10yr Revenue & Net Profit bar charts (side by side) ->
        ROE/ROCE dual-axis line chart.
Page 2: Balance Sheet composition stacked bar -> Cash Flow waterfall
        (latest year) -> Pros (green bullets) -> Cons (red bullets) ->
        Capital Allocation badge.

KPI TILE CHOICE: the spec names "6 KPI tiles" for the tearsheet
without listing which 6. We reuse the exact 6 metrics from the
Sprint 4 Company Profile screen (Day 23: "ROE, ROCE, Net Profit
Margin, D/E, Revenue CAGR 5yr, FCF (latest year)") for consistency
between the dashboard and the printed tearsheet — an analyst
comparing the two should see the same headline numbers.

PROS/CONS SOURCE: pulled from output/pros_cons_generated.csv (this
sprint's Day 30 deliverable), not the source prosandcons table
(only 14 of 92 companies have manually-written text there) — using
the auto-generated file gives every tearsheet real pro/con content.

Layout is built directly on a reportlab Canvas (not Platypus flow)
so KPI tiles, charts, and the header bar can be placed at exact
coordinates per the spec's page-layout description. The Pros/Cons
list uses a Platypus Table with Paragraph cells specifically so long
auto-generated sentences wrap instead of overflowing the page, per
the Day 33 requirement ("All table columns must use WORDWRAP").

Usage
-----
    python src/reports/tearsheet.py            # batch: all companies
    python src/reports/tearsheet.py TCS HDFCBANK RELIANCE SUNPHARMA TATASTEEL
"""

from __future__ import annotations

import io
import logging
import sqlite3
import sys
from pathlib import Path
from typing import Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.platypus import Paragraph, Table, TableStyle

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("reports.tearsheet")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
TEARSHEET_DIR = PROJECT_ROOT / "reports" / "tearsheets"
TEARSHEET_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MIN_YEARS_REQUIRED = 3

# --- palette ---------------------------------------------------------
NAVY = colors.HexColor("#0B2545")
GREEN = colors.HexColor("#1B7A3D")
RED = colors.HexColor("#B3261E")
LIGHT_GREY = colors.HexColor("#F2F4F7")
GOLD = colors.HexColor("#D4AF37")
WHITE = colors.white

PAGE_W, PAGE_H = A4
MARGIN = 15 * mm


# ---------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------

def clean_company_name(raw_name: str) -> str:
    """
    Some companies.company_name values contain an embedded newline
    followed by a descriptive subtitle rather than being a plain
    legal name — e.g. ASIANPAINT is literally
    "Asian Paints\nIndian Multi-National Paint and Coating
    Manufacturing Company" (17 of 92 rows have a trailing/embedded
    newline; 2 of those, ASIANPAINT and APOLLOHOSP, have real
    second-line text). Rendered as a single line in a fixed-width PDF
    header this overflowed the page for ASIANPAINT specifically
    (confirmed via a bulk pdfplumber overflow scan across all 91
    tearsheets). We use only the text before the first newline —
    the actual company name — for any single-line report header.
    """
    return str(raw_name).split("\n")[0].strip()


def load_company_bundle(conn: sqlite3.Connection, company_id: str) -> Optional[dict]:
    """Load company bundle."""
    pl = pd.read_sql("SELECT * FROM profitandloss WHERE company_id=? ORDER BY year", conn, params=(company_id,))
    if len(pl) < MIN_YEARS_REQUIRED:
        return None

    bs = pd.read_sql("SELECT * FROM balancesheet WHERE company_id=? ORDER BY year", conn, params=(company_id,))
    cf = pd.read_sql("SELECT * FROM cashflow WHERE company_id=? ORDER BY year", conn, params=(company_id,))
    ratios_raw = pd.read_sql("SELECT * FROM financial_ratios WHERE company_id=? ORDER BY year", conn, params=(company_id,))
    # Exclude interim/partial periods with no real P&L-derived data (e.g. a
    # balance-sheet-only filing that has no matching cashflow/P&L row for
    # the same period — see cashflow_kpis.py's _sign() bug-fix docstring
    # for the root cause). Matches the "latest-complete" convention
    # already used in peer.py / dashboard/utils/db.py (Sprint 3/4).
    ratios = ratios_raw.dropna(subset=["net_profit_margin_pct"]).reset_index(drop=True)
    company = pd.read_sql("SELECT * FROM companies WHERE id=?", conn, params=(company_id,))
    sector = pd.read_sql("SELECT broad_sector FROM sectors WHERE company_id=?", conn, params=(company_id,))

    if company.empty:
        return None

    return {
        "company_id": company_id,
        "company_name": clean_company_name(company.iloc[0]["company_name"]),
        "sector": sector.iloc[0]["broad_sector"] if not sector.empty else "N/A",
        "pl": pl,
        "bs": bs,
        "cf": cf,
        "ratios": ratios,
    }


def load_pros_cons(company_id: str) -> tuple[list, list]:
    """Load pros cons."""
    path = OUTPUT_DIR / "pros_cons_generated.csv"
    if not path.exists():
        return [], []
    df = pd.read_csv(path)
    sub = df[df["company_id"] == company_id]
    pros = sub[sub["type"] == "pro"]["text"].tolist()
    cons = sub[sub["type"] == "con"]["text"].tolist()
    return pros, cons


def load_capital_allocation_label(company_id: str) -> str:
    """Load capital allocation label."""
    path = OUTPUT_DIR / "cashflow_intelligence.xlsx"
    if not path.exists():
        return "N/A"
    df = pd.read_excel(path)
    row = df[df["company_id"] == company_id]
    if row.empty:
        return "N/A"
    return str(row.iloc[0]["capital_allocation_label"])


# ---------------------------------------------------------------------
# Chart builders -> PNG bytes (matplotlib, Agg backend)
# ---------------------------------------------------------------------

def _fig_to_png_bytes(fig, dpi=150) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def chart_revenue_netprofit(pl: pd.DataFrame) -> bytes:
    """Chart revenue netprofit."""
    tail = pl.tail(10)
    fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.3))
    axes[0].bar(tail["year"], tail["sales"], color="#2F6FED")
    axes[0].set_title("Revenue (Cr)", fontsize=9)
    axes[0].tick_params(axis="x", rotation=60, labelsize=6)
    axes[0].tick_params(axis="y", labelsize=6)

    axes[1].bar(tail["year"], tail["net_profit"], color="#1B7A3D")
    axes[1].set_title("Net Profit (Cr)", fontsize=9)
    axes[1].tick_params(axis="x", rotation=60, labelsize=6)
    axes[1].tick_params(axis="y", labelsize=6)

    fig.tight_layout()
    return _fig_to_png_bytes(fig)


def chart_roe_roce_dual_axis(ratios: pd.DataFrame) -> bytes:
    """Chart roe roce dual axis."""
    tail = ratios.tail(10)
    fig, ax1 = plt.subplots(figsize=(6.4, 2.3))
    ax2 = ax1.twinx()

    ax1.plot(tail["year"], tail["return_on_equity_pct"], color="#2F6FED", marker="o", markersize=3, label="ROE %")
    ax2.plot(tail["year"], tail["return_on_capital_employed_pct"], color="#D4AF37", marker="s", markersize=3, label="ROCE %")

    ax1.set_ylabel("ROE %", fontsize=7, color="#2F6FED")
    ax2.set_ylabel("ROCE %", fontsize=7, color="#B8860B")
    ax1.tick_params(axis="x", rotation=60, labelsize=6)
    ax1.tick_params(axis="y", labelsize=6)
    ax2.tick_params(axis="y", labelsize=6)
    ax1.set_title("ROE vs ROCE (10yr)", fontsize=9)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, fontsize=6, loc="upper left")

    fig.tight_layout()
    return _fig_to_png_bytes(fig)


def chart_balance_sheet_composition(bs: pd.DataFrame) -> bytes:
    """Chart balance sheet composition."""
    tail = bs.tail(10)
    fig, ax = plt.subplots(figsize=(6.4, 2.6))
    ax.bar(tail["year"], tail["equity_capital"] + tail["reserves"], label="Equity", color="#2F6FED")
    bottom1 = tail["equity_capital"] + tail["reserves"]
    ax.bar(tail["year"], tail["borrowings"], bottom=bottom1, label="Borrowings", color="#B3261E")
    bottom2 = bottom1 + tail["borrowings"]
    ax.bar(tail["year"], tail["other_liabilities"], bottom=bottom2, label="Other Liabilities", color="#8892A0")
    ax.set_title("Balance Sheet Composition (Cr)", fontsize=9)
    ax.tick_params(axis="x", rotation=60, labelsize=6)
    ax.tick_params(axis="y", labelsize=6)
    ax.legend(fontsize=6, loc="upper left")
    fig.tight_layout()
    return _fig_to_png_bytes(fig)


def chart_cashflow_waterfall(cf_latest: pd.Series) -> bytes:
    """Chart cashflow waterfall."""
    cfo = cf_latest.get("operating_activity") or 0
    cfi = cf_latest.get("investing_activity") or 0
    cff = cf_latest.get("financing_activity") or 0
    net = cfo + cfi + cff

    labels = ["CFO", "CFI", "CFF", "Net Cash Flow"]
    values = [cfo, cfi, cff, net]
    starts = [0, cfo, cfo + cfi, 0]
    colors_list = ["#1B7A3D" if v >= 0 else "#B3261E" for v in values[:3]] + ["#0B2545"]

    fig, ax = plt.subplots(figsize=(6.4, 2.4))
    ax.bar(labels, values, bottom=[starts[0], starts[1], starts[2], 0], color=colors_list)
    ax.axhline(0, color="black", linewidth=0.6)
    ax.set_title(f"Cash Flow Waterfall — {cf_latest.get('year', 'latest year')} (Cr)", fontsize=9)
    ax.tick_params(axis="x", labelsize=7)
    ax.tick_params(axis="y", labelsize=6)
    fig.tight_layout()
    return _fig_to_png_bytes(fig)


# ---------------------------------------------------------------------
# KPI tile helpers
# ---------------------------------------------------------------------

def compute_kpi_tiles(bundle: dict) -> list[tuple[str, str]]:
    """Compute kpi tiles."""
    ratios = bundle["ratios"]
    latest = ratios.iloc[-1] if len(ratios) else None

    def fmt(val, suffix="%", nd=1):
        """Fmt."""
        if val is None or pd.isna(val):
            return "N/A"
        return f"{val:.{nd}f}{suffix}"

    if latest is None:
        return [("ROE", "N/A"), ("ROCE", "N/A"), ("Net Profit Margin", "N/A"),
                ("D/E", "N/A"), ("Revenue CAGR 5yr", "N/A"), ("FCF (latest yr)", "N/A")]

    return [
        ("ROE", fmt(latest.get("return_on_equity_pct"))),
        ("ROCE", fmt(latest.get("return_on_capital_employed_pct"))),
        ("Net Profit Margin", fmt(latest.get("net_profit_margin_pct"))),
        ("D/E", fmt(latest.get("debt_to_equity"), suffix="x")),
        ("Revenue CAGR 5yr", fmt(latest.get("revenue_cagr_5yr"))),
        ("FCF (latest yr)", fmt(latest.get("free_cash_flow_cr"), suffix=" Cr", nd=0)),
    ]


# ---------------------------------------------------------------------
# PDF page builders
# ---------------------------------------------------------------------

def _draw_header(c: pdfcanvas.Canvas, bundle: dict, page_label: str):
    c.setFillColor(NAVY)
    c.rect(0, PAGE_H - 26 * mm, PAGE_W, 26 * mm, fill=1, stroke=0)
    c.setFillColor(WHITE)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(MARGIN, PAGE_H - 12 * mm, bundle["company_name"])
    c.setFont("Helvetica", 10)
    c.drawString(MARGIN, PAGE_H - 19 * mm, f"{bundle['company_id']}  |  {bundle['sector']}  |  {page_label}")


def _draw_kpi_tiles(c: pdfcanvas.Canvas, tiles: list, top_y: float):
    tile_w = (PAGE_W - 2 * MARGIN - 2 * 4 * mm) / 3
    tile_h = 20 * mm
    for i, (label, value) in enumerate(tiles):
        row, col = divmod(i, 3)
        x = MARGIN + col * (tile_w + 4 * mm)
        y = top_y - row * (tile_h + 4 * mm) - tile_h
        c.setFillColor(LIGHT_GREY)
        c.roundRect(x, y, tile_w, tile_h, 3, fill=1, stroke=0)
        c.setFillColor(NAVY)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(x + 4 * mm, y + tile_h - 9 * mm, value)
        c.setFont("Helvetica", 7.5)
        c.setFillColor(colors.HexColor("#444444"))
        c.drawString(x + 4 * mm, y + 3 * mm, label)
    return top_y - 2 * (tile_h + 4 * mm)


def _draw_image_bytes(c: pdfcanvas.Canvas, png_bytes: bytes, x: float, y: float, w: float, h: float):
    from reportlab.lib.utils import ImageReader
    img = ImageReader(io.BytesIO(png_bytes))
    c.drawImage(img, x, y, width=w, height=h, preserveAspectRatio=True, anchor="n", mask="auto")


def build_page1(c: pdfcanvas.Canvas, bundle: dict):
    """Build page1."""
    _draw_header(c, bundle, "Page 1 of 2")
    tiles = compute_kpi_tiles(bundle)
    y_after_tiles = _draw_kpi_tiles(c, tiles, PAGE_H - 30 * mm)

    chart1 = chart_revenue_netprofit(bundle["pl"])
    chart_h = 55 * mm
    _draw_image_bytes(c, chart1, MARGIN, y_after_tiles - chart_h, PAGE_W - 2 * MARGIN, chart_h)

    chart2 = chart_roe_roce_dual_axis(bundle["ratios"])
    chart2_y = y_after_tiles - chart_h - chart_h - 4 * mm
    _draw_image_bytes(c, chart2, MARGIN, chart2_y, PAGE_W - 2 * MARGIN, chart_h)

    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#888888"))
    c.drawString(MARGIN, 8 * mm, "Nifty 100 Financial Intelligence Platform — auto-generated tearsheet")
    c.showPage()


_PARA_STYLE_GREEN = ParagraphStyle("pro", fontName="Helvetica", fontSize=8.5, leading=11, textColor=GREEN)
_PARA_STYLE_RED = ParagraphStyle("con", fontName="Helvetica", fontSize=8.5, leading=11, textColor=RED)
_PARA_STYLE_BULLET = ParagraphStyle("bullet", fontName="Helvetica-Bold", fontSize=8.5, leading=11)


def _bullets_table(items: list[str], style: ParagraphStyle, bullet_char: str) -> Table:
    rows = []
    for text in items[:8] or ["No data available."]:
        rows.append([Paragraph(bullet_char, ParagraphStyle("b", fontName="Helvetica-Bold", fontSize=9, textColor=style.textColor)),
                     Paragraph(text, style)])
    table = Table(rows, colWidths=[6 * mm, (PAGE_W - 2 * MARGIN - 6 * mm)])
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def build_page2(c: pdfcanvas.Canvas, bundle: dict):
    """Build page2."""
    _draw_header(c, bundle, "Page 2 of 2")

    chart_h = 58 * mm
    top_y = PAGE_H - 30 * mm
    bs_chart = chart_balance_sheet_composition(bundle["bs"])
    _draw_image_bytes(c, bs_chart, MARGIN, top_y - chart_h, PAGE_W - 2 * MARGIN, chart_h)

    cf = bundle["cf"]
    wf_y = top_y - chart_h - chart_h - 4 * mm
    if len(cf):
        wf_chart = chart_cashflow_waterfall(cf.iloc[-1])
        _draw_image_bytes(c, wf_chart, MARGIN, wf_y, PAGE_W - 2 * MARGIN, chart_h)
    else:
        c.setFont("Helvetica-Oblique", 9)
        c.drawString(MARGIN, wf_y + chart_h / 2, "No cash flow data available.")

    y_cursor = wf_y - 6 * mm

    pros, cons = load_pros_cons(bundle["company_id"])
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(GREEN)
    c.drawString(MARGIN, y_cursor, "Pros")
    pros_table = _bullets_table(pros, _PARA_STYLE_GREEN, "+")
    pw, ph = pros_table.wrap(PAGE_W - 2 * MARGIN, 200)
    pros_table.drawOn(c, MARGIN, y_cursor - ph - 3 * mm)

    y_cursor2 = y_cursor - ph - 8 * mm
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(RED)
    c.drawString(MARGIN, y_cursor2, "Cons")
    cons_table = _bullets_table(cons, _PARA_STYLE_RED, "\u2212")
    cw, ch = cons_table.wrap(PAGE_W - 2 * MARGIN, 200)
    cons_table.drawOn(c, MARGIN, y_cursor2 - ch - 3 * mm)

    # Capital allocation badge, bottom-right
    label = load_capital_allocation_label(bundle["company_id"])
    badge_w = min(70 * mm, 10 * mm + 2.6 * mm * len(label))
    badge_x = PAGE_W - MARGIN - badge_w
    badge_y = 12 * mm
    c.setFillColor(GOLD)
    c.roundRect(badge_x, badge_y, badge_w, 9 * mm, 4, fill=1, stroke=0)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(badge_x + badge_w / 2, badge_y + 3 * mm, f"Capital Allocation: {label}")

    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#888888"))
    c.drawString(MARGIN, 8 * mm, "Nifty 100 Financial Intelligence Platform — auto-generated tearsheet")
    c.showPage()


def generate_tearsheet(conn: sqlite3.Connection, company_id: str) -> Optional[Path]:
    """Generate tearsheet."""
    bundle = load_company_bundle(conn, company_id)
    if bundle is None:
        return None

    out_path = TEARSHEET_DIR / f"{company_id}_tearsheet.pdf"
    c = pdfcanvas.Canvas(str(out_path), pagesize=A4)
    build_page1(c, bundle)
    build_page2(c, bundle)
    c.save()
    return out_path


def main():
    """Main."""
    conn = sqlite3.connect(DB_PATH)
    try:
        args = sys.argv[1:]
        if args:
            company_ids = args
        else:
            company_ids = pd.read_sql("SELECT id FROM companies ORDER BY id", conn)["id"].tolist()

        generated, skipped = [], []
        for company_id in company_ids:
            path = generate_tearsheet(conn, company_id)
            if path is None:
                skipped.append(company_id)
                logger.warning("Skipped %s — fewer than %d years of P&L data", company_id, MIN_YEARS_REQUIRED)
            else:
                generated.append(company_id)
                logger.info("Generated %s (%.1f KB)", path.name, path.stat().st_size / 1024)
    finally:
        conn.close()

    if not sys.argv[1:]:
        skipped_path = OUTPUT_DIR / "skipped_tearsheets.csv"
        pd.DataFrame({"company_id": skipped, "reason": [f"fewer than {MIN_YEARS_REQUIRED} years of P&L data"] * len(skipped)}).to_csv(skipped_path, index=False)
        logger.info("Wrote %s (%d companies skipped)", skipped_path, len(skipped))
        logger.info("Generated %d / %d tearsheets (expected: 92 minus skipped).", len(generated), len(company_ids))


if __name__ == "__main__":
    main()
