# Sprint 2 Retrospective — Financial Ratio Engine

**Sprint:** Days 08–14 · Epic 02 — Financial Ratio Engine (42 SP)
**Status:** ✅ COMPLETE — all exit criteria met

## Sprint Goal (as stated)

> By end of Sprint 2, the Ratio Engine must compute 50+ KPIs for all 92
> companies across all available years. The financial_ratios table in
> SQLite must be fully populated. All formula edge cases (negative
> equity, debt-free companies, CAGR turnarounds, bank carve-out) must
> be handled correctly and logged. All 20 KPI formula unit tests must
> pass.

**Result: Goal met**, with one important, documented caveat on ROCE
data quality (see below).

## Exit Criteria — Definition of Done

| # | Criterion | Result |
|---|---|---|
| 1 | `SELECT COUNT(*) FROM financial_ratios` >= 1,100 rows | ✅ 1,155 rows |
| 2 | All 14 required KPI columns populated, zero null-only columns | ✅ 45 KPI columns total, zero null-only |
| 3 | All 20 KPI formula unit tests pass with 0 failures | ✅ 56/56 KPI tests pass (108/108 total incl. Sprint 1) |
| 4 | Manual spot-check: ROE & Revenue CAGR for 3 companies within 0.1% | ✅ 3/3 exact match (0.000000pp diff) — see `output/sprint2_manual_spotcheck.csv` |
| 5 | `ratio_edge_cases.log` exists, every entry documented | ✅ 54 anomalies logged, all categorised |
| 6 | Sprint 2 review completed and signed off | ✅ this document |

## What we built

- `src/analytics/ratios.py` — profitability (NPM, OPM, ROE, ROCE, ROA)
  and leverage/efficiency (D/E, ICR, Net Debt, Asset Turnover) ratio
  functions, all None-safe on division-by-zero/negative-denominator.
- `src/analytics/cagr.py` — CAGR engine with all 6 documented edge
  cases (normal, DECLINE_TO_LOSS, TURNAROUND, BOTH_NEGATIVE, ZERO_BASE,
  INSUFFICIENT), computed for 3/5/10-year windows.
- `src/analytics/cashflow_kpis.py` — FCF, CFO Quality Score, CapEx
  Intensity, FCF Conversion Rate, and the 8-pattern capital allocation
  classifier.
- `src/analytics/populate_financial_ratios.py` — orchestrates all of
  the above across the full 92-company universe and writes the
  `financial_ratios` table (45 KPI/flag columns, 1,155 rows) plus
  `output/capital_allocation.csv`.
- `src/analytics/day13_edge_case_log.py` — bank ROCE carve-out
  verification + source-vs-engine cross-validation, writing
  `output/ratio_edge_cases.log`.
- `tests/kpi/` — 56 unit tests (target was 20; Day-by-day targets in
  the source doc actually summed to 26, we exceeded both).
- `output/sprint2_manual_spotcheck.csv` — 3-company manual ROE/CAGR
  cross-check, all exact matches.
- `output/sprint2_screener_preview.csv` — Day 14 screener preview
  (ROE>15%, D/E<1): 38 companies.

## Key numbers

- **financial_ratios**: 1,155 rows × 45 KPI/flag columns (union of
  P&L/BS/CF company-years, vs. the doc's 1,184-row estimate for the
  pre-computed reference file).
- **capital_allocation.csv** pattern distribution: Reinvestor (392),
  Mixed (205), Shareholder Returns (195), Pre-Revenue (111), Growth
  Funded by Debt (100), Liquidating Assets (95), Distress Signal (38),
  Downsizing/Deleveraging via Asset Sales (16 — our added 8th
  pattern), Cash Accumulator (3).
- **Financials-sector D/E flag suppression**: verified 0 violations —
  no Financials-sector company was incorrectly high-leverage-flagged.
- **ROCE/ROE anomalies vs source**: 36 ROCE + 17 ROE anomalies logged
  and categorised (32 version differences, 20 formula discrepancies
  reclassified down to 13 once magnitude-based detection was added, 7
  implausible-magnitude data issues, 1 fraction-scale source issue —
  see below).

## Decisions & deviations from the source doc (logged transparently)

1. **`financial_ratios` table replaced, not appended.** Sprint 1
   loaded a pre-computed `financial_ratios.xlsx` as a staging table
   also named `financial_ratios`. This sprint renames that table to
   `financial_ratios_raw` (preserved for the Day 13 cross-check) and
   rebuilds `financial_ratios` as the engine-computed analytical
   table. The database now has 13 tables, not 12 — this is intentional
   and is what every downstream module should query.

2. **8th capital-allocation pattern added.** The source doc names 8
   pattern labels but two share the same sign combination
   `(+,-,-)` (Reinvestor / Shareholder Returns, sub-classified by
   dividend payout), leaving the sign combination `(-,+,-)` unlabelled.
   We added **"Downsizing / Deleveraging via Asset Sales"** for that
   case — it occurs in 16 real company-years and needed a label for
   `capital_allocation.csv` to have complete coverage.

3. **ROCE anomaly categorisation refined mid-sprint.** Our first pass
   lumped every large ROCE discrepancy into "formula discrepancy."
   On inspection, 7 of those (INDIGO, BEL, HAL, ICICIPRULI, HDFCLIFE,
   and others) had **engine-computed ROCE values in the hundreds or
   thousands of percent** — not a methodology disagreement, but a
   near-zero capital-employed denominator in the balance sheet data.
   We added a distinct category, "data source issue (implausible
   magnitude)," for these. **This independently reconfirms the HAL
   balance-sheet anomaly flagged in the Sprint 1 manual DQ review**
   (`docs/sprint_retros/sprint1_day06_dq_review.md`) — the same root
   cause (an implausibly small total_assets figure) now visibly
   distorts HAL's ROCE.

4. **CAGR window calculation uses row-position, not calendar-year
   gaps.** `cagr_for_windows()` counts back N *rows* of annual history,
   not N calendar years. Since a handful of companies have irregular
   history (interim entries, gaps), a "5-year CAGR" is occasionally
   computed over a slightly different actual calendar span. This is a
   documented simplification, not a silent error — flagged here for
   Sprint 3+ awareness.

5. **Sector company counts**: the source doc says 19 companies in the
   Financials broad_sector; our loaded `sectors.xlsx` data has 23. Same
   pattern of doc-vs-data mismatch as Sprint 1 — used the actual data.

## Day 14 screener preview — important caveat

The ROE>15% / D/E<1 preset screener returns **38 companies** (within
the 15–50 target range), and the bulk of the list — TCS, Infosys,
HUL, ITC, Nestlé, Asian Paints, Bajaj Auto, etc. — makes clear
business sense as quality large caps.

**However**, the top of the list is currently distorted by the same
near-zero-denominator issue from item 3 above: **BEL (4,744% ROE), HAL
(3,817% ROE), and INDIGO (893% ROE)** rank #1–3 purely because their
balance sheet denominators are implausibly small, not because they are
genuinely the highest-quality companies in the universe. **Recommend:
exclude or cap these 3 tickers from any ROE-ranked screener output
until the underlying balance sheet figures are corrected or
investigated with the data provider** — otherwise Sprint 3's screener
and Sprint 3's Financial Health Score will both inherit this
distortion.

## What went well

- Manual ROE/CAGR spot-check matched to 6 decimal places (not just
  within the 0.1% tolerance) — strong confidence in formula
  correctness.
- The D/E high-leverage-flag suppression for Financials-sector
  companies verified cleanly with zero violations on the first run.
- 56 KPI unit tests, all passing, covering every documented edge case
  (negative equity, debt-free ICR, all 6 CAGR flags, all 8+1 capital
  allocation patterns).
- The Day 13 cross-check caught a real bug in our own ICR labelling
  (rows with missing P&L data were mislabelled "Debt Free" instead of
  "N/A") — fixed before this table was finalised, not after.

## Carry-forward items for Sprint 3

- **Exclude/cap BEL, HAL, INDIGO** (and monitor ICICIPRULI, HDFCLIFE)
  from ROE/ROCE-ranked screener output and the Financial Health Score
  until their balance sheet data is verified — this is now a
  cross-sprint-confirmed data issue, not speculation.
- `financial_ratios_raw` remains available in the database for any
  future comparison against the original supplementary file.
- Screener/Health Score modules should treat `composite_quality_score`
  (already computed in `financial_ratios`) as a starting point — its
  ROE and ROCE inputs inherit the same denominator-distortion risk for
  the 7 flagged companies.
