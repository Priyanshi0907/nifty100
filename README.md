# Nifty 100 Financial Intelligence Platform

Full 45-day, 6-sprint build. This is the **whole-project folder** —
every sprint adds to it in place; nothing gets moved into a separate
folder per sprint.

## Sprint Progress

| Sprint | Focus | Days | Status |
|---|---|---|---|
| 1 | Data Foundation (ETL, schema, DQ rules) | 1–7 | ✅ Complete |
| 2 | Financial Ratio Engine | 8–14 | ✅ Complete |
| 3 | Screener, Scoring & Sector Analytics | 15–21 | ✅ Complete |
| 4 | Streamlit Dashboard + Valuation | 22–28 | ✅ Complete |
| 5 | Intelligence, NLP & PDF Reports | 29–35 | ✅ Complete |
| 6 | Testing, Documentation & Delivery | 36–45 | ⬜ Not started |

Each sprint's retrospective and any manual review notes live in
`docs/sprint_retros/sprintN_*.md`. `output/` always reflects the
**current, regenerable** state of the pipeline (latest audit, DQ
results, test report) — it gets overwritten by `make load` / `make test`,
it is not a sprint-by-sprint archive.

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt --break-system-packages   # or use a venv

# 2. Configure environment
cp config/.env.template .env

# 3. Build the full pipeline (each stage depends on the one before it)
make load        # Sprint 1 — ETL + 16 DQ rules
make ratios       # Sprint 2 — Financial Ratio Engine
make screener      # Sprint 3 — Screener + Peer Engine
make valuation      # Sprint 4 — FCF yield, sector median P/E, valuation flags
make report        # Sprint 5 — NLP, cash flow intelligence, tearsheets, sector/portfolio PDFs

# 4. Run the test suite (327 tests across all 5 sprints)
make test

# 5. Launch the dashboard — opens on http://localhost:8501
make dashboard
```

## Sprint 1 — Data Foundation ✅

- **`data/nifty100.db`** — SQLite database, 12 tables loaded from all
  12 source Excel files (7 core + 5 supplementary), FK-integrity
  verified (`PRAGMA foreign_key_check` → 0 rows).
- **`output/load_audit.csv`** — per-table row counts, rejections, dedup
  counts, runtime.
- **`output/validation_failures.csv`** — all 16 DQ rule violations
  (DQ-01 … DQ-16) with severity, table, company, year, field, issue.
- **`output/parse_failures.csv`** — every row rejected at normalisation
  time (bad year format, bad ticker, FK orphan) with the raw value and
  reason.
- **`output/pytest_report.html`** — 52 passing unit + integration tests.
- **`docs/sprint_retros/sprint1_day06_dq_review.md`** — manual 5-company spot check.
- **`docs/sprint_retros/sprint1_retro.md`** — sprint retrospective, decisions log,
  and carry-forward items for Sprint 2.
- **`notebooks/exploratory_queries.sql`** — 10 verified SQL queries.

## Sprint 2 — Financial Ratio Engine ✅

- **`financial_ratios` table** — rebuilt as the engine-computed
  analytical table (45 KPI/flag columns, 1,155 rows). The Sprint 1
  pre-computed supplementary table is preserved as
  `financial_ratios_raw`.
- **`output/capital_allocation.csv`** — 8-pattern capital allocation
  label for every company-year (we added a 9th/gap-filling label,
  "Downsizing / Deleveraging via Asset Sales", for full coverage).
- **`output/ratio_edge_cases.log`** — 54 source-vs-engine anomalies
  (ROCE/ROE), each categorised as fraction-scale, implausible-
  magnitude, version-difference, or formula-discrepancy.
- **`output/sprint2_manual_spotcheck.csv`** — 3-company manual ROE/
  Revenue CAGR cross-check, exact match to 6 decimal places.
- **`output/sprint2_screener_preview.csv`** — Day 14 ROE>15%/D/E<1
  screener preview (38 companies).
- **`src/analytics/ratios.py`, `cagr.py`, `cashflow_kpis.py`,
  `populate_financial_ratios.py`, `day13_edge_case_log.py`**
- **`tests/kpi/`** — 56 unit tests.
- ⚠️ **Known issue carried to Sprint 3**: BEL, HAL, and INDIGO show
  implausible ROCE/ROE (hundreds–thousands of percent) due to a
  near-zero balance-sheet denominator — the same root cause as the
  HAL anomaly flagged in Sprint 1's manual review. See
  `docs/sprint_retros/sprint2_retro.md` for the full explanation and
  the recommendation to exclude/cap these tickers from ranked
  screener output until the source data is corrected.

## Sprint 3 — Screener + Peer Engine ✅

- **`output/screener_output.xlsx`** — 6 sheets, one per preset, 20 KPI
  columns, green/red criteria highlighting. Quality Compounder (22),
  Value Pick (10), Growth Accelerator (19), Dividend Champion (30),
  Debt-Free Blue Chip (18), Turnaround Watch (28). All 6 within the
  5-50 target range.
- **`output/peer_comparison.xlsx`** — 11 sheets (one per peer group),
  percentile colour bands, gold benchmark-row highlight, median summary row.
- **`peer_percentiles` table** — 560 rows (56 companies × 10 metrics ×
  11 groups), D/E inverted so lower leverage = higher percentile.
- **`reports/radar_charts/`** — 92 PNG 8-axis radar charts (56 peer-
  group-benchmarked, 36 Nifty100-benchmarked).
- **`config/screener_config.yaml`** — all 15 spec'd filters + 1 added
  (`dividend_payout_max`), 6 analyst-editable presets.
- **`src/screener/{snapshot,engine,composite_score,export_screener_xlsx,day21_review}.py`**
- **`src/analytics/{peer,radar_charts,export_peer_comparison_xlsx}.py`**
- **`tests/screener/`, `tests/peer/`, `tests/dq/`** — 30 new tests (134 total).
- ⚠️ **SBIN has zero balance sheet rows** across all years — makes
  ROE/ROCE/D/E/Asset Turnover unavailable for it. SBIN is also the
  benchmark company for "Public Sector Banks," so this is directly
  visible in `peer_comparison.xlsx`. Flagged for the data provider.
- Note: Value Pick's P/E and P/B thresholds were widened from the
  literal sprint brief (P/E<20/P/B<3.0 → P/E<=35/P/B<=5.0) to bring
  its result count into the 5-50 range — justified by the master
  project doc's own stated "10-25 expected companies" for this preset.
  See `docs/sprint_retros/sprint3_retro.md` for the full reasoning.
- See `docs/sprint_retros/sprint3_retro.md` for the full write-up,
  including the INDIGO/HAL/BEL ROE+ROCE data-quality issue confirmed
  carrying through from Sprint 2.

## Sprint 4 — Streamlit Dashboard + Valuation ✅

**Run it:** `make dashboard` (or `streamlit run src/dashboard/app.py`
directly) — opens on `http://localhost:8501`. Requires `make load`,
`make ratios`, `make screener`, and `make valuation` to have been run
first (the dashboard reads their output; it doesn't compute anything
itself).

### The 8 screens

| # | Screen | What it shows |
|---|---|---|
| 1 | **Home** | 6 summary KPI tiles (avg ROE, median P/E/D/E, total companies, median Rev CAGR, debt-free count), a sector-breakdown donut chart, top-5 companies by composite quality score, and a year selector that updates every tile. |
| 2 | **Company Profile** | Search by name or ticker → company card (sector, sub-sector, description), 6 KPI tiles, 10-year Revenue/Profit bar chart, ROE vs ROCE line chart, and pros/cons badges. Shows a warning banner for any of the 6 known-data-quality tickers (SBIN, BEL, HAL, INDIGO, ABB, LT) instead of silently displaying bad data. |
| 3 | **Screener** | 10 metric sliders + 6 preset buttons (Quality/Value/Growth/Dividend/Debt-Free/Turnaround), a live-updating results table, and a CSV download button. Reuses Sprint 3's filter engine directly. |
| 4 | **Peer Comparison** | Pick any of the 11 peer groups → 8-axis radar chart (company vs peer average) + a side-by-side KPI table with the benchmark company highlighted gold. |
| 5 | **Trend Analysis** | Search a company, overlay up to 3 metrics on a 10-year line chart with YoY % change annotations. |
| 6 | **Sector Analysis** | Bubble chart (Revenue × ROE, sized by Market Cap, coloured by sub-sector) plus a sector median ROE bar chart. |
| 7 | **Capital Allocation Map** | Treemap of all 92 companies by their Sprint 2 capital-allocation pattern; pick a pattern to see its company list. |
| 8 | **Annual Reports** | Search a company → list of annual report years with clickable BSE PDF links. An opt-in checkbox runs a live link-availability check (skipped by default since it needs outbound internet access). |

### Valuation module

`src/analytics/valuation.py` computes, for all 92 companies:
FCF Yield, 5-year median P/E, sector median P/E, and a Caution/
Discount/Fair flag (P/E > 1.5× sector median → Caution; < 0.7× →
Discount). Outputs `output/valuation_summary.xlsx` (92 rows) and
`output/valuation_flags.csv` (44 flagged: 14 Caution, 30 Discount).

### Verification (no browser available in the build environment)

Every screen was run headlessly with Streamlit's own `AppTest`
framework rather than just asserted to work:
- **Profile, Trend Analysis, Annual Reports** (ticker-driven screens):
  **all 92 real tickers swept, zero exceptions**, including every
  known edge case.
- **Screener**: all 6 presets, extreme slider values (all-min,
  all-max), and the untouched default all verified.
- **Peer Comparison**: all 11 groups. **Sector Analysis**: all 10 sectors.
- The real `streamlit run` process was also launched and confirmed to
  serve a genuine 200 OK response on localhost.
- Two real bugs (a slider/preset state-management bug and a NaN-in-
  unrelated-column exclusion bug) were found and fixed by this
  testing, not shipped. See `docs/sprint_retros/sprint4_retro.md`.

### New data-quality findings

- **ABB**: source data's `company_name`/`about_company` describe
  Abbott India (pharma), not the real ABB India Ltd (Industrials).
- **L&T**: `about_company` field contains a description of the
  country Lithuania, not the company.

Both — plus SBIN/BEL/HAL/INDIGO from earlier sprints — are
consolidated in `src/dashboard/utils/data_quality.py` and surfaced as
a visible warning banner on the Profile screen.

## Sprint 5 — Intelligence, NLP & PDF Reports ✅

**Run it:** `make report` (or the individual `make nlp` / `make
cashflow-intel` / `make tearsheets` / `make sector-reports` / `make
portfolio` targets). Requires `make load`, `make ratios`, and `make
screener` to have been run first.

- **`output/analysis_parsed.csv`** — 64 text fields parsed from the
  `analysis` table (period/percentage extraction), 0 failures.
  Cross-validated against the Ratio Engine and a directly-computed
  trailing stock-price CAGR (`output/nlp_cross_validation.csv`).
- **`output/pros_cons_generated.csv`** — all 24 rules (12 pro + 12
  con) from the spec, confidence-scored; 536 rows across 92 companies,
  every company has ≥1 pro and ≥1 con (verified programmatically on
  every run — see `src/nlp/pros_cons_generator.py` for the
  percentile-based coverage-fallback design for companies matching
  zero rules on a side).
- **`output/cashflow_intelligence.xlsx`** — 92 rows: CFO quality,
  CapEx intensity, FCF CAGR/conversion, distress/deleveraging flags,
  latest capital-allocation pattern. `output/distress_alerts.csv` (13
  flagged) and `output/pattern_changes.csv` (481 genuine YoY pattern
  changes).
- **`reports/tearsheets/`** — 91 two-page company PDFs (JIOFIN
  skipped — 2 years of P&L data, below the 3-year minimum; logged to
  `output/skipped_tearsheets.csv`). Charts: 10yr Revenue/Net Profit
  bars, ROE/ROCE dual-axis line, Balance Sheet composition stacked
  bar, Cash Flow waterfall, wordwrapped Pros/Cons, Capital Allocation
  badge. Verified with a bulk pdfplumber bounding-box scan across all
  91 files (0 overflow) in addition to the 5-company visual spot check
  the spec names (TCS, HDFCBANK, RELIANCE, SUNPHARMA, TATASTEEL).
- **`reports/sector/`** — 10 sector PDFs (median KPI tiles + full
  company table per `broad_sector`; see `sector_report.py` docstring
  for why 10, not the spec's literal "11" — no 11-member grouping in
  the database covers the full 92-company universe).
- **`reports/portfolio/portfolio_summary.pdf`** — 92 pages,
  alphabetical by ticker, 6 KPI tiles with trend arrows (direction-
  aware — a falling D/E is an "improvement" arrow, not a "decline").
- **`src/nlp/{parser,pros_cons_generator}.py`,
  `src/analytics/cashflow_intelligence.py`,
  `src/reports/{tearsheet,sector_report,portfolio_summary}.py`**
- **`tests/nlp/`, `tests/cashflow_intel/`, `tests/reports/`** — 53 new
  unit tests (327 total).
- ⚠️ **Two cross-sprint bugs found and fixed this sprint** (not new
  code — pre-existing since Sprint 2): (1) missing cash-flow data was
  silently classified as "Pre-Revenue" instead of "No Data" (101 of
  1,156 `capital_allocation.csv` rows affected, including TCS and
  RELIANCE); (2) the same root cause broke several "latest year per
  company" lookups once (1) was fixed and stopped masking it — this
  sprint's own new tearsheet/cashflow-intelligence/sector-report code
  hadn't yet adopted the "latest-complete" convention Sprint 3/4 had
  already established in `peer.py`/`dashboard/utils/db.py`. Both
  fixed, regression-tested, and every downstream Sprint 2–4 output
  regenerated with the full test suite re-verified green before
  Sprint 5 continued. See `docs/sprint_retros/sprint5_retro.md` for
  the full writeup.



```
data/raw/               7 core Excel files (read-only source)
data/supporting/        5 supplementary Excel files (read-only source)
data/nifty100.db        SQLite database (built by `make load` + `make ratios` + `make screener`)
db/schema.sql            14-table schema, PK/FK constraints, indexes
src/etl/                  Sprint 1 — normaliser.py, loader.py, validator.py
src/analytics/            Sprint 2-5 — ratios.py, cagr.py, cashflow_kpis.py,
                          populate_financial_ratios.py, peer.py, radar_charts.py,
                          export_peer_comparison_xlsx.py, valuation.py,
                          cashflow_intelligence.py
src/screener/             Sprint 3-4 — snapshot.py, engine.py, composite_score.py,
                          export_screener_xlsx.py
src/dashboard/            Sprint 4 — app.py, pages/ (8 screens), utils/
                          (db.py, charts.py, metrics.py, data_quality.py)
src/nlp/                  Sprint 5 — parser.py, pros_cons_generator.py
src/reports/              Sprint 5 — tearsheet.py, sector_report.py, portfolio_summary.py
src/api/                  Sprint 6 — FastAPI server
tests/etl/, tests/kpi/, tests/screener/,
tests/peer/, tests/dq/, tests/dashboard/,
tests/nlp/, tests/cashflow_intel/, tests/reports/    327 pytest tests total
output/                  Operational artefacts (regenerated by each `make` stage)
docs/sprint_retros/      Point-in-time sprint records — one retro per sprint
notebooks/               exploratory_queries.sql
reports/radar_charts/    92 PNG radar charts
reports/tearsheets/      91 two-page company PDFs
reports/sector/          10 sector PDFs
reports/portfolio/       portfolio_summary.pdf (92 pages)
config/.env.template, config/screener_config.yaml
requirements.txt         Grows as later sprints add libraries
Makefile                 load, ratios, screener, valuation, nlp, cashflow-intel,
                          tearsheets, sector-reports, portfolio, report, test,
                          dashboard, api, clean
```

## Key design decisions from Sprint 1 (see `docs/sprint_retros/sprint1_retro.md` for full detail)

1. **12 tables, not 10.** The source project doc names an inconsistent
   table count across sections. We load all 12 source files 1:1 as
   staging tables for full traceability — nothing is silently dropped.
2. **FK-orphan rejection.** `companies.xlsx` covers 92 tickers; 8
   tickers appear in child tables but not in that master list (e.g.
   WIPRO, ZOMATO). These 455 orphan rows are rejected and logged per
   DQ-03, which is why table row counts are below the doc's rough
   estimates — this is correct, intentional behaviour.
3. **Messy year labels handled deliberately.** Interim/partial-year
   labels ("Mar 2016 9m"), "TTM", and stray floats ("2024.5") are
   rejected rather than guessed at, to protect CAGR accuracy in
   Sprint 2.
4. **DQ-13 (URL validity)** is a format-only check in this sandboxed
   build environment (no live network egress to bseindia.com). A live
   HTTP check should be re-run before production sign-off.

## Next up: Sprint 6 (Days 36–45)

Per the master doc: Testing, Documentation & Delivery. Carry-forward
items from Sprint 5:
- Reuse `src/dashboard/utils/data_quality.py`'s registry (SBIN, BEL,
  HAL, INDIGO, ABB, LT) for any Sprint 6 API output rather than
  re-discovering these issues a fourth time.
- BEL, HAL, INDIGO still need exclusion/capping from any ranked output.
- The "latest-complete" convention (dropna on `net_profit_margin_pct`
  before taking a company's latest ratios row) is now used in 6+
  places across the codebase. If Sprint 6's API layer adds another
  "latest year" lookup, it needs the same guard — worth promoting to a
  single shared helper.
- `stock_price_cagr` text values diverge from the directly-computed
  trailing stock-price CAGR by more than 5pp for several companies
  (`output/nlp_cross_validation.csv`) — not yet root-caused.
