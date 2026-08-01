# Sprint 5 Retrospective — Intelligence, NLP & PDF Reports

**Sprint:** Days 29–35 · Epics 07, 08 & 09 — Cash Flow Intelligence +
Reports + NLP (70 SP)
**Status:** ✅ COMPLETE — all exit criteria met

## Sprint Goal (as stated)

> By end of Sprint 5, the NLP module must auto-generate pros and cons
> for all 92 companies with confidence scores. The Cash Flow
> Intelligence module must classify every company by CFO quality,
> CapEx intensity, and capital allocation pattern. All 92 company
> tearsheet PDFs and 11 sector PDFs must be generated with no text
> overflow or layout errors.

**Result: Goal met**, with two documented count deviations (91
tearsheets, 10 sector PDFs — see below) and one significant
cross-sprint data bug found and fixed during this sprint.

## Exit Criteria — Definition of Done

| # | Criterion | Result |
|---|---|---|
| 1 | `pros_cons_generated.csv` has ≥1 pro and ≥1 con for every company | ✅ 92/92 — verified programmatically on every run |
| 2 | All 92 tearsheets exist, ≥30 KB each | ⚠️ 91/92 — JIOFIN skipped (2 years of P&L data, below the Day 34 task's own 3-year minimum); all 91 generated are 87.7–142.8 KB, well above 30 KB |
| 3 | Visual review of 5 tearsheets: no overflow, no blank pages | ✅ TCS, HDFCBANK, RELIANCE, SUNPHARMA, TATASTEEL reviewed visually + programmatically (pdfplumber bounding-box scan); extended to all 91 — 0 overflow, 0 near-blank pages |
| 4 | `cashflow_intelligence.xlsx` has 92 rows, all required columns | ✅ 92 rows × 11 columns |
| 5 | Sprint 5 review completed and signed off | ✅ this document |

## What we built

- `src/nlp/parser.py` — regex-based parser for the analysis.xlsx text
  fields (10 Years:/TTM:/Last Year: shapes), cross-validated against
  the Ratio Engine and a directly-computed trailing stock-price CAGR.
- `src/nlp/pros_cons_generator.py` — all 24 rules (12 pro + 12 con)
  from the spec, confidence-scored, plus a percentile-based coverage
  fallback for companies matching zero rules on a side.
- `src/analytics/cashflow_intelligence.py` — CFO quality, CapEx
  intensity, distress/deleveraging detection, and the Day 32 pattern-
  change report, built on top of Sprint 2's `cashflow_kpis.py`.
- `src/reports/tearsheet.py` — 2-page ReportLab tearsheet per company
  (matplotlib charts + wordwrapped Pros/Cons table).
- `src/reports/sector_report.py` — one summary PDF per broad_sector.
- `src/reports/portfolio_summary.py` — one-page-per-company portfolio
  summary with trend arrows.
- `tests/nlp/`, `tests/cashflow_intel/`, `tests/reports/` — 53 new
  unit tests (7 conftest-scoped test modules).

## Key numbers

- `analysis_parsed.csv`: 64/64 text fields parsed, 0 failures (source
  data only covers 4 companies — see parser.py docstring).
- `pros_cons_generated.csv`: 536 rows across 92 companies (after the
  latest-year bug fix below — was 309 before it).
- `pros_cons_fallback_log.csv`: 34 companies needed the percentile
  fallback on at least one side (down from 59 before the fix).
- `cashflow_intelligence.xlsx`: 92 rows; 13 companies flagged for
  distress (`distress_alerts.csv`).
- `pattern_changes.csv`: 481 genuine year-over-year pattern changes
  (566 raw transitions before excluding "No Data" periods — see bug
  fix below).
- Tearsheets: 91 generated (87.7–142.8 KB each), 1 skipped (JIOFIN).
- Sector PDFs: 10 (see deviation #2 below).
- Portfolio summary: 92 pages, alphabetical by ticker, 0 overflow.

## Bugs found and fixed this sprint (cross-sprint, not new-code-only)

This sprint's exit criteria don't just describe Sprint 5's own code —
building the Cash Flow Intelligence module required reading Sprint 2's
`classify_capital_allocation()` output closely enough that a
pre-existing defect became visible. Two related bugs were found and
fixed, both regression-tested, with all downstream Sprint 2/3/4
outputs regenerated afterward (full 274-test suite re-verified green
before continuing):

1. **Missing cash-flow data silently classified as "Pre-Revenue."**
   `cashflow_kpis._sign()` returned `'-'` for a `None` input, so a
   company-year with no actual cashflow-statement row (a stray
   `2024-09` interim balance-sheet-only filing present in
   `balancesheet.xlsx` but absent from `cashflow.xlsx`/
   `profitandloss.xlsx` for the same period) was silently scored
   `(-,-,-)` = "Pre-Revenue." This affected **101 of 1,156**
   `capital_allocation.csv` rows, including TCS, RELIANCE, and INFY —
   companies that are obviously not pre-revenue. Fixed to return an
   explicit `None`/"No Data" label instead of fabricating a pattern.
   A second, sneakier layer of the same bug: pandas coerces `None` to
   `NaN` when a mixed-type column is built from a list of records, so
   `x is None` alone didn't actually catch the real pipeline path —
   `_sign()` now checks for NaN too. Regression tests in
   `tests/kpi/test_cashflow_kpis.py::TestMissingCashflowDataRegression`.

2. **The same phantom "latest year" silently broke several
   "latest row per company" lookups across this sprint's own new
   code**, once bug #1 stopped masking it with a fake-but-plausible
   label: `tearsheet.py`'s KPI tiles, `cashflow_intelligence.py`'s
   `cfo_quality_score`/`capex_intensity_pct`, `sector_report.py`'s
   median tiles, and `pros_cons_generator.py`'s single-year rules
   (`d.latest`) were all naively doing `sort_values("year").tail(1)`
   on `financial_ratios`, which — for 82 of 92 companies — picked the
   BS-only interim period with almost every P&L-derived field NaN.
   TCS's tearsheet, for example, showed "N/A" for ROE/ROCE/Net Profit
   Margin/Revenue CAGR/FCF despite having a complete FY2024-03 row one
   step earlier. **Sprint 3 and 4 had already solved this correctly**
   (`peer.py`, `dashboard/utils/db.py` both `dropna(subset=
   ["net_profit_margin_pct"])` before taking the latest row — the
   dashboard code even calls this "latest-complete" in a docstring) —
   this sprint's new modules just hadn't followed that convention yet.
   Fixed consistently across all four Sprint 5 modules; all downstream
   outputs regenerated. `pros_cons_generated.csv` alone went from 309
   to 536 rows once real rules could actually see real data.

3. **ASIANPAINT/APOLLOHOSP header overflow.** 17 of 92
   `companies.company_name` values contain an embedded newline; 2 of
   those (ASIANPAINT, APOLLOHOSP) have a genuine second-line subtitle
   ("Asian Paints\nIndian Multi-National Paint and Coating
   Manufacturing Company"). Rendered as one line in the tearsheet
   header this overflowed the page for ASIANPAINT — caught by a bulk
   pdfplumber bounding-box scan across all 91 tearsheets, not by the
   5-company spot check. Fixed with `clean_company_name()` (first line
   only), reused by `sector_report.py` and `portfolio_summary.py`.

## Decisions & deviations from the source doc (logged transparently)

1. **91 tearsheets, not 92.** The Day 34 exit-criteria bullet says
   "all 92" but the Day 34 daily task itself specifies the skip rule
   and says to verify `ls reports/tearsheets/ | wc -l` returns "92 (or
   92 minus number of skipped tickers)" — JIOFIN has only 2 years of
   P&L data (below its own 3-year minimum), so it is skipped and
   logged to `output/skipped_tearsheets.csv`, matching the daily
   task's own formula.

2. **10 sector PDFs, not 11.** No grouping in the database is both
   named "sector" and has exactly 11 members. `sectors.broad_sector`
   has 10 values and covers all 92 companies; Sprint 3's
   `peer_groups.peer_group_name` has 11 values but by design only
   covers 56 of 92 companies (36 have no peer group — see
   `peer.py`/`radar_charts.py`). A sector report whose job is "list of
   all companies in sector" is a worse deliverable if it silently
   drops 39% of the universe, so we used `broad_sector` (full
   coverage, 10 PDFs) — same reasoning pattern as the Sprint 1
   "10 tables"/11-name mismatch and the Sprint 3 "14 DQ rules" count.

3. **NLP parse-failure log renamed.** The spec names the Day 29
   failure log `output/parse_failures.csv` — identical to Sprint 1's
   existing ETL row-rejection log at that same path. Writing there
   would have silently overwritten a signed-off Sprint 1 deliverable.
   Used `output/nlp_parse_failures.csv` instead (0 rows — all 64
   fields parsed cleanly).

4. **Pro Rule 11 implemented per its text, not its title.** The spec's
   rule title says "Revenue CAGR > PAT CAGR" but its accompanying text
   ("Revenue growing slower than profits shows improving operating
   leverage") describes the opposite inequality. Implemented the
   text's actual condition (PAT CAGR > Revenue CAGR) since that is
   what "operating leverage" means.

5. **Coverage-guarantee fallback for pros/cons.** With 3–13 years of
   history per company and rules gated on their condition being
   literally true, some companies match zero pro rules or zero con
   rules — correctly, not as a bug. Rather than omit those companies
   (breaking the exit criterion) or invent a rule result that isn't
   actually true for them, each gets one `rule_id="FALLBACK"` entry: a
   factually-grounded, neutral percentile statement using whichever of
   5 baseline metrics (ROE, OPM, ROCE, ICR, D/E) is available and most
   (or least) favourable versus peers. Logged to
   `output/pros_cons_fallback_log.csv` for auditability.

## What went well

- All 24 pros/cons rules match the spec's exact wording, formulas, and
  thresholds.
- The bulk pdfplumber overflow scan (all 91 tearsheets + all 10 sector
  PDFs + the 92-page portfolio summary, checking every character's
  bounding box against page dimensions) caught two real defects
  (ASIANPAINT overflow, the phantom-latest-year N/A tiles) that a
  5-file manual spot check would very plausibly have missed, since
  neither defect appeared in the 5 companies the spec names for manual
  review.
- Finding and fixing the missing-cashflow-data bug improved data
  quality for Sprint 2/3/4 outputs too, not just Sprint 5's — every
  downstream artifact (financial_ratios, capital_allocation.csv,
  screener_output.xlsx, peer_comparison.xlsx, radar charts,
  valuation_summary.xlsx) was regenerated and the full test suite
  re-verified green before Sprint 5 continued.

## Carry-forward items for Sprint 6

- `stock_price_cagr` text values diverge from the directly-computed
  trailing stock-price CAGR by more than 5pp for several companies
  (see `output/nlp_cross_validation.csv`) — worth a source-data
  investigation, not yet root-caused.
- The "latest-complete" convention (dropna on `net_profit_margin_pct`
  before taking a company's latest ratios row) is now used in 6+
  places across the codebase (`peer.py`, `dashboard/utils/db.py`,
  `tearsheet.py`, `cashflow_intelligence.py`, `sector_report.py`,
  `pros_cons_generator.py`). If Sprint 6's API layer adds another
  "latest year" lookup, it needs the same guard — worth promoting to a
  single shared helper rather than re-implementing a 7th time.
