"""
analyst_guide.py
==================
Sprint 6, Day 44 — generates docs/analyst_guide.pdf, a 10+ page
user guide covering: the Streamlit screener, navigating each of the
8 dashboard screens, generating PDF tearsheets, calling the REST API
(with curl examples), and troubleshooting common issues.

Usage:
    python src/reports/analyst_guide.py
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PATH = PROJECT_ROOT / "docs" / "analyst_guide.pdf"

NAVY = colors.HexColor("#0f172a")
ACCENT = colors.HexColor("#6366f1")
LIGHT_BG = colors.HexColor("#f1f5f9")

styles = getSampleStyleSheet()
styles.add(ParagraphStyle("GuideTitle", parent=styles["Title"], textColor=NAVY, fontSize=26, spaceAfter=6))
styles.add(ParagraphStyle("GuideSubtitle", parent=styles["Normal"], textColor=colors.HexColor("#475569"), fontSize=12))
styles.add(
    ParagraphStyle(
        "H1", parent=styles["Heading1"], textColor=NAVY, fontSize=17, spaceBefore=18, spaceAfter=8,
        borderColor=ACCENT, borderWidth=0, leftIndent=0,
    )
)
styles.add(ParagraphStyle("H2", parent=styles["Heading2"], textColor=ACCENT, fontSize=13, spaceBefore=12, spaceAfter=6))
styles.add(ParagraphStyle("Body", parent=styles["Normal"], fontSize=10, leading=14, spaceAfter=6))
styles.add(
    ParagraphStyle(
        "GuideCode", parent=styles["Normal"], fontName="Courier", fontSize=8.5, leading=12,
        backColor=LIGHT_BG, borderPadding=6, spaceAfter=10, spaceBefore=4,
    )
)
styles.add(ParagraphStyle("Caption", parent=styles["Normal"], fontSize=8.5, textColor=colors.grey, spaceAfter=10))


def code_block(text: str) -> Table:
    """Renders a monospace code block with a light background box."""
    escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    p = Paragraph(escaped.replace("\n", "<br/>"), styles["GuideCode"])
    t = Table([[p]], colWidths=[6.4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return t


def bullets(items: list[str]) -> ListFlowable:
    """Renders a bulleted list from plain-text items."""
    return ListFlowable(
        [ListItem(Paragraph(i, styles["Body"]), bulletColor=ACCENT) for i in items],
        bulletType="bullet",
        start="circle",
        leftIndent=18,
    )


def build_story() -> list:
    story = []

    # --- Cover ---
    story.append(Spacer(1, 1.6 * inch))
    story.append(Paragraph("Nifty 100 Financial Intelligence Platform", styles["GuideTitle"]))
    story.append(Paragraph("Analyst Guide", styles["GuideSubtitle"]))
    story.append(Spacer(1, 0.3 * inch))
    story.append(
        Paragraph(
            "A practical guide to the Streamlit screener, the 8-screen dashboard, "
            "PDF tearsheet generation, and the REST API — for analysts using the "
            "platform day to day, not for the engineering team maintaining it.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.5 * inch))
    story.append(
        Paragraph(
            "Sprint 6, Day 44 deliverable &middot; covers the platform as of the "
            "Sprint 6 (Days 36-45) sign-off",
            styles["Caption"],
        )
    )
    story.append(PageBreak())

    # --- Table of contents (static, since this is a short guide) ---
    story.append(Paragraph("Contents", styles["H1"]))
    toc_items = [
        "1. Getting started",
        "2. Using the Streamlit screener",
        "3. Navigating the dashboard's 8 screens",
        "4. Generating PDF tearsheets",
        "5. Calling the REST API",
        "6. Troubleshooting common issues",
        "7. Known data-quality flags to expect",
    ]
    story.append(bullets(toc_items))
    story.append(PageBreak())

    # --- 1. Getting started ---
    story.append(Paragraph("1. Getting started", styles["H1"]))
    story.append(
        Paragraph(
            "The pipeline builds in stages, and each stage depends on the one before "
            "it — run them in this order the first time, or after pulling a fresh copy "
            "of the source Excel files.",
            styles["Body"],
        )
    )
    story.append(
        code_block(
            "pip install -r requirements.txt --break-system-packages\n"
            "cp config/.env.template .env\n\n"
            "make load        # Sprint 1 -- ETL + 16 DQ rules\n"
            "make ratios      # Sprint 2 -- Financial Ratio Engine\n"
            "make screener    # Sprint 3 -- Screener + Peer Engine\n"
            "make valuation   # Sprint 4 -- FCF yield, valuation flags\n"
            "make report      # Sprint 5 -- NLP, tearsheets, sector/portfolio PDFs\n"
            "make clustering  # Sprint 6 -- KMeans archetypes, outlier report\n"
            "make test        # 378 tests across all 6 sprints"
        )
    )
    story.append(
        Paragraph(
            "Once that's done, the two analyst-facing entry points are the "
            "<b>dashboard</b> (<font face='Courier'>make dashboard</font>, "
            "opens on localhost:8501) and the <b>REST API</b> "
            "(<font face='Courier'>make api</font>, opens on localhost:8000). "
            "Both read the same SQLite database and can run at the same time "
            "without conflict.",
            styles["Body"],
        )
    )

    # --- 2. Screener ---
    story.append(Paragraph("2. Using the Streamlit screener", styles["H1"]))
    story.append(
        Paragraph(
            "The Screener screen (sidebar &rarr; <b>Screener</b>) lets you filter all "
            "92 companies by 10 metric sliders, or start from one of 6 presets and "
            "adjust from there.",
            styles["Body"],
        )
    )
    story.append(Paragraph("Presets", styles["H2"]))
    story.append(
        bullets(
            [
                "<b>Quality Compounder</b> — ROE &gt; 15%, D/E &lt; 1.0, FCF &gt; 0, Revenue CAGR 5yr &gt; 10%",
                "<b>Value Pick</b> — P/E &le; 35, P/B &le; 5.0, D/E &le; 2.0, Dividend Yield &gt; 1%",
                "<b>Growth Accelerator</b> — PAT CAGR 5yr &gt; 20%, Revenue CAGR 5yr &gt; 15%, D/E &lt; 2.0",
                "<b>Dividend Champion</b> — Dividend Yield &gt; 2%, Payout &lt; 80%, FCF &gt; 0",
                "<b>Debt-Free Blue Chip</b> — D/E = 0, ROE &gt; 12%, Revenue &gt; 5,000 Cr",
                "<b>Turnaround Watch</b> — Revenue CAGR 3yr &gt; 10%, latest-year FCF positive, falling D/E",
            ]
        )
    )
    story.append(Paragraph("Workflow", styles["H2"]))
    story.append(
        bullets(
            [
                "Click a preset button to auto-fill the sliders, or set them manually.",
                "The results table updates live as sliders move — no separate 'Run' button.",
                "A result-count label above the table tells you how many companies match "
                "(all 6 presets are tuned to return between 5 and 50 companies).",
                "Click <b>Download CSV</b> to export the currently filtered, currently "
                "visible columns.",
                "The <b>Financials sector is automatically excluded from the D/E "
                "filter</b> — high leverage is structurally normal for banks/NBFCs/"
                "insurers, so applying a D/E cap to them would exclude the entire sector.",
            ]
        )
    )

    story.append(PageBreak())

    # --- Understanding the KPIs ---
    story.append(Paragraph("Understanding the KPIs", styles["H1"]))
    story.append(
        Paragraph(
            "Every screen and endpoint in the platform draws from the same set of "
            "computed KPIs. This section defines the ones you'll see most often.",
            styles["Body"],
        )
    )
    kpi_rows = [
        ["Metric", "Definition"],
        ["ROE (Return on Equity)", "Net profit / (equity capital + reserves) x 100. Returns None if equity+reserves <= 0."],
        ["ROCE (Return on Capital Employed)", "EBIT / (equity + reserves + borrowings) x 100. Banks/NBFCs/insurers use a sector-relative benchmark instead of an absolute threshold."],
        ["D/E (Debt-to-Equity)", "Borrowings / (equity capital + reserves). Returns 0 (not None) for debt-free companies. The screener's D/E filter is automatically skipped for the Financials sector."],
        ["ICR (Interest Coverage Ratio)", "(Operating profit + other income) / interest. Shown as 'Debt Free' rather than a number when interest expense is zero."],
        ["CAGR (3yr / 5yr / 10yr)", "((end/start)^(1/n) - 1) x 100 for Revenue, PAT, and EPS. A negative-to-positive swing is flagged TURNAROUND rather than computed as a misleading CAGR; a positive-to-negative swing is flagged DECLINE_TO_LOSS."],
        ["FCF (Free Cash Flow)", "Operating cash flow + investing cash flow. Can be negative -- that's allowed and meaningful, not an error state."],
        ["CFO Quality Score", "5-year average of CFO / PAT. Above 1.0 = High Quality, 0.5-1.0 = Moderate, below 0.5 = Accrual Risk."],
        ["Capital Allocation Pattern", "One of 9 labels (e.g. Reinvestor, Shareholder Returns, Distress Signal) derived from the sign combination of CFO, CFI, and CFF for a given year."],
        ["Composite Quality Score", "0-100 scale blending Profitability (35%), Cash Quality (30%), Growth (20%), and Leverage (15%), each metric winsorised at the 10th/90th percentile before scaling."],
        ["Cluster Archetype", "One of 5 KMeans-assigned labels (e.g. High-Quality Compounders, Emerging Growth, Distressed or Turnaround) based on ROE, D/E, Revenue CAGR 5yr, FCF CAGR 5yr, and OPM."],
    ]
    tbl_data = [[Paragraph(c, styles["Body"]) for c in row] for row in kpi_rows]
    t_kpi = Table(tbl_data, colWidths=[1.7 * inch, 4.7 * inch], repeatRows=1)
    t_kpi.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(t_kpi)
    story.append(PageBreak())

    # --- 3. Dashboard screens ---    story.append(Paragraph("3. Navigating the dashboard's 8 screens", styles["H1"]))
    screen_rows = [
        ["#", "Screen", "What it's for"],
        ["1", "Home", "Portfolio-level KPI tiles, sector donut chart, top-5 by composite score, year selector"],
        ["2", "Company Profile", "Search a ticker &rarr; company card, 6 KPI tiles, 10yr charts, pros/cons"],
        ["3", "Screener", "10 sliders + 6 presets, live results table, CSV export (see Section 2)"],
        ["4", "Peer Comparison", "Pick a peer group &rarr; 8-axis radar chart + KPI table, benchmark row highlighted"],
        ["5", "Trend Analysis", "Overlay up to 3 metrics on a 10yr line chart with YoY annotations"],
        ["6", "Sector Analysis", "Bubble chart (Revenue x ROE, sized by Market Cap) + sector median bar chart"],
        ["7", "Capital Allocation Map", "Treemap of all 92 companies by capital-allocation pattern; click to filter"],
        ["8", "Annual Reports", "Search a ticker &rarr; annual report links per year, with optional live-link check"],
    ]
    tbl_data = [[Paragraph(c, styles["Body"]) for c in row] for row in screen_rows]
    t = Table(tbl_data, colWidths=[0.35 * inch, 1.5 * inch, 4.55 * inch], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "The Company Profile and Annual Reports screens show a yellow warning "
            "banner for any of the 6 tickers with a known source-data issue (see "
            "Section 7) instead of silently displaying bad data.",
            styles["Body"],
        )
    )

    # --- 4. Tearsheets ---
    story.append(Paragraph("4. Generating PDF tearsheets", styles["H1"]))
    story.append(
        Paragraph(
            "Every company has a pre-generated 2-page tearsheet PDF in "
            "<font face='Courier'>reports/tearsheets/</font>. To regenerate all of "
            "them (e.g. after a data refresh):",
            styles["Body"],
        )
    )
    story.append(code_block("make tearsheets\n# or directly:\npython src/reports/tearsheet.py"))
    story.append(
        Paragraph(
            "To build a tearsheet for specific companies only, pass their tickers:",
            styles["Body"],
        )
    )
    story.append(code_block("python src/reports/tearsheet.py TCS HDFCBANK RELIANCE"))
    story.append(
        Paragraph(
            "<b>Note:</b> JIOFIN is intentionally skipped (fewer than 3 years of "
            "P&amp;L data — logged to <font face='Courier'>output/skipped_tearsheets.csv</font>). "
            "91 of 92 companies have a tearsheet. You can also fetch any company's "
            "tearsheet on demand via the API — see Section 5.",
            styles["Body"],
        )
    )

    # --- 5. API ---
    story.append(Paragraph("5. Calling the REST API", styles["H1"]))
    story.append(
        Paragraph(
            "Start the server with <font face='Courier'>make api</font> "
            "(or <font face='Courier'>cd src/api &amp;&amp; uvicorn main:app --port 8000</font>). "
            "Interactive documentation (Swagger UI) is available at "
            "<font face='Courier'>http://localhost:8000/docs</font> once it's running — "
            "you can try every endpoint from the browser without writing any code. "
            "An OpenAPI 3.0 spec (<font face='Courier'>docs/openapi.json</font>) and a "
            "ready-to-import Postman collection (<font face='Courier'>docs/postman_collection.json</font>) "
            "are also provided.",
            styles["Body"],
        )
    )
    story.append(Paragraph("Example requests", styles["H2"]))
    story.append(code_block("curl http://localhost:8000/api/v1/health"))
    story.append(
        Paragraph("Check API status and per-table row counts before trusting any other endpoint.", styles["Caption"])
    )
    story.append(code_block("curl http://localhost:8000/api/v1/companies/TCS"))
    story.append(Paragraph("Full company profile: static fields + sector + latest-year ratios.", styles["Caption"]))
    story.append(
        code_block(
            'curl "http://localhost:8000/api/v1/screener?min_roe=15&max_de=1&min_rev_cagr_5yr=10"'
        )
    )
    story.append(
        Paragraph(
            "Run a custom screen with any combination of min_roe, max_de, min_fcf, "
            "sector, min_rev_cagr_5yr, min_pat_cagr_5yr, max_pe. Returns HTTP 400 if "
            "any threshold isn't numeric, or if sector isn't a real broad_sector value.",
            styles["Caption"],
        )
    )
    story.append(code_block("curl http://localhost:8000/api/v1/companies/TCS/tearsheet -o tcs.pdf"))
    story.append(Paragraph("Downloads the pre-generated tearsheet PDF directly.", styles["Caption"]))
    story.append(code_block('curl "http://localhost:8000/api/v1/peers/IT Services"'))
    story.append(
        Paragraph("All companies in a peer group, with percentile rank for each of 10 metrics.", styles["Caption"])
    )
    story.append(code_block("curl http://localhost:8000/api/v1/portfolio/stats"))
    story.append(
        Paragraph("P10 through P90 percentile table for 10 core KPIs across all 92 companies.", styles["Caption"])
    )
    story.append(Paragraph("All 16 endpoints", styles["H2"]))
    story.append(
        bullets(
            [
                "GET /health",
                "GET /companies, /companies/{ticker}, /companies/{ticker}/pl, /bs, /cashflow, /ratios, /tearsheet",
                "GET /companies/{ticker}/documents",
                "GET /screener",
                "GET /sectors, /sectors/{sector}/companies",
                "GET /peers/{group_name}, /companies/{ticker}/peers/compare",
                "GET /market-cap/{ticker}",
                "GET /portfolio/stats",
            ]
        )
    )

    story.append(PageBreak())
    story.append(Paragraph("Full endpoint reference", styles["H2"]))
    ep_rows = [
        ["Method & path", "Query params", "Returns"],
        ["GET /health", "-", "Status, per-table row counts, uptime, version"],
        ["GET /companies", "sector, market_cap_category, search", "All 92 companies with id, name, sector, ROE, ROCE"],
        ["GET /companies/{ticker}", "-", "Full profile: static fields + sector + latest ratios"],
        ["GET /companies/{ticker}/pl", "from_year, to_year (YYYY-MM)", "P&amp;L history array"],
        ["GET /companies/{ticker}/bs", "from_year, to_year", "Balance sheet history array"],
        ["GET /companies/{ticker}/cashflow", "from_year, to_year", "Cash flow history array"],
        ["GET /companies/{ticker}/ratios", "year (optional)", "All computed KPIs, one year or full history"],
        ["GET /companies/{ticker}/tearsheet", "-", "Binary PDF download (application/pdf)"],
        ["GET /companies/{ticker}/documents", "check_live (bool)", "Annual report links + is_url_valid flag"],
        ["GET /screener", "min_roe, max_de, min_fcf, sector, min_rev_cagr_5yr, min_pat_cagr_5yr, max_pe", "Ranked company list with composite score"],
        ["GET /sectors", "-", "All 10 broad sectors with company_count, median ROE/PE/DE"],
        ["GET /sectors/{sector}/companies", "-", "Companies in that sector with latest KPIs"],
        ["GET /peers/{group_name}", "-", "All companies in the peer group + percentile ranks"],
        ["GET /companies/{ticker}/peers/compare", "-", "8-axis radar data: company vs peer group average"],
        ["GET /market-cap/{ticker}", "-", "Historical P/E, P/B, EV/EBITDA, dividend yield (simulated data)"],
        ["GET /portfolio/stats", "-", "P10-P90 percentile table for 10 core KPIs"],
    ]
    tbl_data = [[Paragraph(c, styles["Body"]) for c in row] for row in ep_rows]
    t_ep = Table(tbl_data, colWidths=[2.3 * inch, 2.0 * inch, 2.1 * inch], repeatRows=1)
    t_ep.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ]
        )
    )
    story.append(t_ep)
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "All 16 endpoints are GET-only (read-only API, no write operations in "
            "Sprint 6). Every {ticker}-scoped endpoint returns HTTP 404 for an "
            "unknown ticker; /sectors/{sector}/companies and /peers/{group_name} "
            "return 404 for an unknown sector/group name; /screener returns HTTP "
            "400 for a non-numeric threshold or unknown sector.",
            styles["Body"],
        )
    )

    # --- 6. Troubleshooting ---
    story.append(Paragraph("6. Troubleshooting common issues", styles["H1"]))
    trouble_rows = [
        ["Symptom", "Likely cause / fix"],
        [
            "Dashboard or API won't start — import error",
            "An earlier `make` stage hasn't been run. The dashboard/API read tables "
            "that only exist after `make load` -> `make ratios` -> `make screener` -> "
            "`make valuation` have run, in that order.",
        ],
        [
            "A company shows 'N/A' for ROE / D/E / Asset Turnover",
            "Check Section 7 first — SBIN has zero balance-sheet rows across all "
            "years, so these are genuinely unavailable, not a bug.",
        ],
        [
            "GET /companies/{ticker}/tearsheet returns 404",
            "Either the ticker doesn't exist (check GET /companies first), or it's "
            "JIOFIN, the one company skipped from tearsheet generation.",
        ],
        [
            "Screener API call returns HTTP 400",
            "A threshold parameter wasn't numeric, or `sector` wasn't one of the 10 "
            "real broad_sector values (see GET /sectors for the list).",
        ],
        [
            "Company Profile screen shows a yellow warning banner",
            "Expected behaviour for the 6 known-data-quality tickers (Section 7) — "
            "not an application error.",
        ],
        [
            "Annual Reports screen link shows 'Report unavailable'",
            "The live-link checkbox is opt-in and needs outbound internet access to "
            "bseindia.com; it's off by default in sandboxed environments.",
        ],
    ]
    tbl_data = [[Paragraph(c, styles["Body"]) for c in row] for row in trouble_rows]
    t2 = Table(tbl_data, colWidths=[2.1 * inch, 4.3 * inch], repeatRows=1)
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(t2)

    # --- 7. Known data quality flags ---
    story.append(Paragraph("7. Known data-quality flags to expect", styles["H1"]))
    story.append(
        Paragraph(
            "These are documented source-data issues, not application bugs — every "
            "screen and API endpoint either surfaces or defensively handles each one "
            "rather than silently showing bad numbers.",
            styles["Body"],
        )
    )
    story.append(
        bullets(
            [
                "<b>BEL, HAL, INDIGO</b> — near-zero balance-sheet denominators produce "
                "implausible ROE/ROCE (hundreds to thousands of percent). Excluded/"
                "capped from ranked screener output.",
                "<b>SBIN</b> — zero balance-sheet rows across all years; ROE/ROCE/D/E/"
                "Asset Turnover are genuinely unavailable. Also the Public Sector "
                "Banks peer-group benchmark.",
                "<b>ABB</b> — company_name/about_company describe Abbott India "
                "(pharma), not the real ABB India Ltd (Industrials).",
                "<b>L&amp;T</b> — about_company field describes the country "
                "Lithuania, not the company.",
                "<b>JIOFIN</b> — fewer than 3 years of P&amp;L data; skipped from "
                "tearsheet generation.",
            ]
        )
    )

    story.append(PageBreak())

    # --- Appendix: Makefile reference ---
    story.append(Paragraph("Appendix: Makefile command reference", styles["H1"]))
    make_rows = [
        ["Command", "What it does", "Depends on"],
        ["make load", "ETL: loads all 12 source Excel files into nifty100.db, runs 16 DQ rules", "-"],
        ["make ratios", "Financial Ratio Engine: computes 45+ KPI columns for all 92 companies", "make load"],
        ["make screener", "Builds the screener config, 6 presets, composite score, peer percentiles", "make ratios"],
        ["make valuation", "FCF yield, sector median P/E, Caution/Discount/Fair flags", "make ratios"],
        ["make nlp", "Parses analysis.xlsx text fields, auto-generates pros/cons", "make ratios"],
        ["make cashflow-intel", "CFO quality, CapEx intensity, distress/deleveraging flags", "make ratios"],
        ["make tearsheets", "Generates all 91 two-page company tearsheet PDFs", "make nlp, make cashflow-intel"],
        ["make sector-reports", "Generates the 10 sector summary PDFs", "make ratios"],
        ["make portfolio", "Generates the 92-page portfolio summary PDF", "make ratios"],
        ["make report", "Runs nlp, cashflow-intel, tearsheets, sector-reports, and portfolio together", "make ratios"],
        ["make clustering", "KMeans archetypes, elbow plot, correlation heatmap, outlier report", "make ratios"],
        ["make dashboard", "Launches the Streamlit dashboard on localhost:8501", "make load, ratios, screener, valuation"],
        ["make api", "Launches the FastAPI server on localhost:8000", "make load, ratios, screener, valuation"],
        ["make test", "Runs the full pytest suite (378 tests) and writes output/pytest_report.html", "-"],
        ["make clean", "Removes __pycache__ and test artefacts. The database is never touched.", "-"],
    ]
    tbl_data = [[Paragraph(c, styles["Body"]) for c in row] for row in make_rows]
    t_make = Table(tbl_data, colWidths=[1.5 * inch, 3.4 * inch, 1.5 * inch], repeatRows=1)
    t_make.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ]
        )
    )
    story.append(t_make)
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "For anything not covered here — the underlying formulas, the full "
            "16-DQ-rule list, or how a specific number was derived — the sprint "
            "retrospectives in docs/sprint_retros/ have the complete engineering "
            "record for every sprint, and every source module in src/ has a module-"
            "level docstring explaining its design decisions.",
            styles["Body"],
        )
    )

    return story


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUTPUT_PATH),
        pagesize=LETTER,
        leftMargin=0.85 * inch,
        rightMargin=0.85 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title="Nifty 100 Financial Intelligence Platform -- Analyst Guide",
    )
    doc.build(build_story())
    print(f"Wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
