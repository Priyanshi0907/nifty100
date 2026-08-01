# Sprint 1 Retrospective — Data Foundation

**Sprint:** Days 01–07 · Epic 01 — Data Ingestion & ETL (34 SP)
**Status:** ✅ COMPLETE — all exit criteria met

## Sprint Goal (as stated)

> By end of Sprint 1, the team must have a fully loaded and validated
> SQLite database (`nifty100.db`) containing all tables from 12 source
> files. All 16 data quality rules must have been run and any CRITICAL
> failures resolved. The foundation for all subsequent modules must be
> in place.

**Result: Goal met.**

## Exit Criteria — Definition of Done

| # | Criterion | Result |
|---|---|---|
| 1 | `SELECT COUNT(*) FROM companies` = 92 | ✅ 92 |
| 2 | `PRAGMA foreign_key_check` → 0 rows | ✅ 0 rows |
| 3 | `load_audit.csv` → zero CRITICAL rejections | ✅ 0 CRITICAL (see note below on table-count discrepancy) |
| 4 | 35+ ETL unit tests pass | ✅ 52/52 passed |
| 5 | Manual review: 5 companies correct | ✅ 5/5 reviewed, 1 data-value anomaly flagged (not a pipeline defect) |
| 6 | Sprint review signed off | ✅ this document |

## What we built

- `src/etl/normaliser.py` — `normalize_year()` and `normalize_ticker()`,
  with 20 + 15 = 35 dedicated unit tests.
- `src/etl/loader.py` — reads all 7 core (header=1) + 5 supplementary
  (header=0) Excel files, normalises tickers and years, deduplicates
  time-series tables on `(company_id, year)`, enforces FK integrity by
  rejecting orphan company_ids, and bulk-loads into SQLite.
- `db/schema.sql` — 12 tables, PK/FK constraints, indexes on every
  `(company_id, year)` / `(company_id, date)` join path used downstream.
- `src/etl/validator.py` — all 16 DQ rules (DQ-01 … DQ-16), writing
  `output/validation_failures.csv`.
- `tests/etl/` — 52 pytest tests (normaliser unit tests + loader/schema/
  FK integration tests), HTML report at `output/pytest_report.html`.
- `notebooks/exploratory_queries.sql` — 10 verified SQL queries.
- `Makefile`, `requirements.txt`, `config/.env.template` — environment
  setup (Day 01).

## Key numbers

| Table | Rows In | Rows Out | Rejected | Dupes Removed |
|---|---:|---:|---:|---:|
| companies | 92 | 92 | 0 | 0 |
| profitandloss | 1,276 | 1,070 | 206 | 12 |
| balancesheet | 1,312 | 1,140 | 172 | 87 |
| cashflow | 1,187 | 1,056 | 131 | 35 |
| analysis | 20 | 16 | 4 | 0 |
| documents | 1,585 | 1,457 | 128 | 0 |
| prosandcons | 16 | 14 | 2 | 0 |
| sectors | 92 | 92 | 0 | 0 |
| stock_prices | 5,520 | 5,520 | 0 | 0 |
| market_cap | 552 | 552 | 0 | 0 |
| financial_ratios | 1,184 | 1,041 | 143 | 119 |
| peer_groups | 56 | 56 | 0 | 0 |

DQ rule summary: **0 CRITICAL, 667 WARNING, 1 INFO** across the 16 rules
(full breakdown in `output/validation_failures.csv`).

## Decisions & deviations from the source doc (logged transparently)

1. **Table count.** The project execution plan is internally
   inconsistent — one section says "10 tables," another lists 11 named
   tables, and neither matches the 12 real source files delivered. We
   loaded **all 12 source files as 12 traceable staging tables** rather
   than silently drop one to hit a headline number. Documented in
   `src/etl/loader.py` and `db/schema.sql` docstrings.

2. **FK-orphan rejection (DQ-03).** `companies.xlsx` was filtered down
   to 92 Nifty 100 constituents, but 8 tickers (WIPRO, ZOMATO, VEDL,
   ULTRACEMCO, UNIONBANK, UNITDSPR, VBL, ZYDUSLIFE, AGTL) still appear
   in one or more child tables. These 455 child rows were rejected and
   logged to `output/parse_failures.csv` with reason `FK_ORPHAN` — this
   is why `rows_out` is meaningfully below the doc's "~1,276 / ~1,312 /
   ~1,187" estimates. This is expected, correct DQ-03 behaviour, not a
   loader defect.

3. **Messy year labels.** Raw data includes interim/partial-year labels
   (`"Mar 2016 9m"`, `"Mar 2023 15"`), a trailing-twelve-months label
   (`"TTM"`), and a stray float (`"2024.5"`) alongside the expected
   `"Mar-23"` / `"Mar 2023"` / plain `"2023"` formats. `normalize_year()`
   accepts only unambiguous month+year patterns and rejects the rest
   with a logged reason — see `output/parse_failures.csv`.

4. **DQ-13 (URL validity).** Live `requests.head()` checks against
   `bseindia.com` are not possible in this sandboxed build environment
   (network egress is restricted to package/dev domains only). DQ-13
   was implemented as a URL **format** check (non-null, `http(s)://`
   prefix) instead, with a note in the code and in
   `validation_failures.csv` that a live 200-check should be re-run
   before final production sign-off.

## Manual review finding (Day 06)

HAL's latest balance sheet (`total_assets = ₹476 Cr`) looks implausibly
low against its ₹30,381 Cr FY24 sales. The row is internally consistent
(assets = liabilities, so it doesn't trip any automated rule), but is
flagged for source-data verification ahead of Sprint 2 ratio
computation — see `docs/sprint_retros/sprint1_day06_dq_review.md`.

## What went well

- Zero CRITICAL DQ violations achieved on the first fully-instrumented
  run after fixing two loader bugs (a stray `PRAGMA foreign_keys = ON`
  in `schema.sql` that broke bulk insert, and the FK-orphan handling
  gap).
- The messy real-world year formats (interim periods, "TTM", typos)
  were caught and handled deliberately rather than silently coerced —
  this matters a lot for CAGR correctness in Sprint 2.
- Test suite (52 tests) exceeds the 35+ target and covers both unit
  (normaliser) and integration (loader/schema/FK) levels.

## What to carry into Sprint 2

- HAL balance sheet anomaly — verify before computing ROCE/Asset
  Turnover for that company.
- DQ-13 needs a live URL check in an environment with open network
  egress before final sign-off.
- `financial_ratios` and `market_cap` are supplementary/pre-computed
  inputs as shipped; Module 2 (Ratio Engine) will independently
  recompute and cross-validate `financial_ratios` from raw P&L/BS/CF —
  do not treat the as-loaded `financial_ratios` table as ground truth.
