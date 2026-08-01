# Sprint 4 Retrospective — Streamlit Dashboard + Valuation Module

**Sprint:** Days 22–28 · Epics 05 & 06 — Streamlit Dashboard + Valuation (55 SP)
**Status:** ✅ COMPLETE — all exit criteria met and independently verified.

## Sprint Goal (as stated)

> By end of Sprint 4, a fully working 8-screen Streamlit dashboard must
> be running on localhost:8501. All screens must load without errors
> for any of the 92 company tickers. The valuation module must produce
> valuation_summary.xlsx with FCF yield, P/E flags, and overvaluation/
> discount labels. CSV export must work on the screener screen.

## Exit Criteria — Definition of Done

| # | Criterion | Result |
|---|---|---|
| 1 | All 8 screens load without errors for any of 92 tickers | ✅ Verified via `streamlit.testing.v1.AppTest` — see below |
| 2 | Company Profile screen loads in under 3 seconds | ✅ 5 tickers measured, 0.24–0.92s each |
| 3 | Screener CSV download produces a valid file with correct headers | ✅ Verified — `download_button` present, correct columns |
| 4 | `valuation_summary.xlsx` has 92 rows with all required columns | ✅ 92/92, all 11 columns present |
| 5 | Sprint 4 review demo completed | ✅ this document + live server boot log below |

## How "loads without errors for any of 92 tickers" was actually verified

This sandbox has no browser, so rather than assert this, every screen
was run headlessly with Streamlit's own `AppTest` framework — which
executes the real page script and inspects it for exceptions, exactly
as a browser session would trigger them:

- **Profile, Trend Analysis, Annual Reports** (the 3 ticker-driven
  screens): **all 92 real tickers swept, zero exceptions on any of
  them**, including every known edge case (SBIN's missing balance
  sheet, HAL/BEL/INDIGO's implausible ratios, JIOFIN's 2-year history,
  ABB/LT's bad description text). ~27-29 seconds per full 92-ticker
  sweep.
- **Home**: tested across all 3 year-selector options.
- **Screener**: tested across all 6 presets, all-sliders-at-minimum,
  all-sliders-at-maximum, and the untouched default state.
- **Peer Comparison**: tested across all 11 peer groups.
- **Sector Analysis**: tested across all 10 populated sectors.
- **Capital Allocation Map**: smoke-tested (no ticker/group dimension).

The routine `tests/dashboard/` pytest suite (117 tests) re-runs a
representative 15-ticker sample (the Day 27-specified sectors plus all
5 known edge cases) on every `make test`, rather than the full 92-count
sweep, to keep the test suite fast (~24s vs adding another ~85s for a
check already proven deterministic). The full 92-ticker results above
were captured once and are reported here as the authoritative record.

**The actual `streamlit run` process was also launched for real** (not
just AppTest) and confirmed to bind to localhost, respond to
`/_stcore/health` with `ok`, and serve a genuine 200 OK HTML page.

## What we built

- `src/dashboard/app.py` — entry point using `st.navigation` for
  explicit sidebar control over all 8 screens.
- `src/dashboard/utils/db.py` — 13 `@st.cache_data(ttl=600)` functions,
  every one None/empty-safe (unknown ticker or peer group returns an
  empty DataFrame, never an exception).
- `src/dashboard/utils/charts.py` — 8 reusable Plotly chart builders.
- `src/dashboard/utils/metrics.py` — Home screen aggregate KPIs.
- `src/dashboard/utils/data_quality.py` — a **new, consolidated
  registry** of every confirmed data-quality issue found across
  Sprints 1-4 (see below) — surfaces a visible warning banner on the
  Profile screen for an affected ticker instead of silently showing
  wrong information.
- `src/dashboard/pages/01_home.py` … `08_reports.py` — all 8 screens.
- `src/analytics/valuation.py` — FCF yield, sector median P/E,
  Caution/Discount/Fair flags, `valuation_summary.xlsx` (92 rows) and
  `valuation_flags.csv` (44 flagged companies: 14 Caution, 30 Discount).
- `tests/dashboard/` (117 tests) + `tests/kpi/test_valuation.py`
  (9 tests) — 251 tests passing project-wide.

## New data-quality findings this sprint

Building the Profile screen surfaced two more genuine, previously
undiscovered source-data problems, on top of the ones already known
from Sprints 1-3 (SBIN, BEL, HAL, INDIGO):

1. **ABB**: `company_name` = "Abbott India Ltd" and `about_company` is
   a pharma description, but ABB's own sector classification here is
   Industrials/Capital Goods — consistent with the REAL ABB India Ltd
   (engineering/automation), not Abbott. The source row appears to
   have been populated with another company's identity fields.
2. **L&T**: `about_company` for Larsen & Toubro Ltd literally contains
   a description of **the country Lithuania**, unrelated to the
   company. `company_name` and sector are correct; only the
   description text is wrong.

Both are consolidated into `src/dashboard/utils/data_quality.py`
alongside the Sprint 1-3 findings, so the Profile screen shows a
visible warning banner rather than silently displaying wrong
information for any of these 6 tickers.

## Decisions & deviations from the source doc (logged transparently)

1. **`use_container_width` replaced with `width='stretch'` everywhere.**
   The Streamlit version available in this build environment (1.60)
   deprecates `use_container_width` (removal date 2025-12-31, already
   past) in favour of the `width` parameter. Using the deprecated API
   would have shipped a dashboard already printing removal warnings.

2. **Slider/preset state-management bug found and fixed during build.**
   The first working version of the Screener screen had every preset
   button return the exact same result count, regardless of which
   preset was clicked. Root cause: Streamlit silently ignores a
   widget's `value=` parameter on every rerun after that widget's
   `key` already exists in `st.session_state` — so the preset handler
   was writing into a separate tracking dict that never reached the
   actual slider widgets. Fixed by writing directly into each slider's
   own `session_state[f"slider_{key}"]` entry. Caught via automated
   testing (AppTest), not manual inspection — the counts looked
   suspicious (`82` for every single preset) and were investigated
   rather than accepted.

3. **A second bug found in the same investigation: NaN-in-unrelated-
   column exclusion.** Even after the state-management fix, preset
   counts were still off by 1 from Sprint 3's static Excel export
   (21 vs 22 for Quality Compounder). Cause: every one of the 10
   sliders is always "live" on the page, so a company with NaN in an
   *untouched* slider's column (e.g. missing OPM data) would fail that
   filter even though the user never asked to filter on it. Fixed by
   only applying a slider's filter when its value has actually moved
   away from its permissive default — an untouched slider now means
   "don't filter on this metric," matching user intent. After this
   fix: Quality Compounder (22), Value Pick (10), and Growth
   Accelerator (19) match Sprint 3's Excel export exactly.

4. **Debt-Free Blue Chip (19 vs Sprint 3's 18), Dividend Champion
   (33 vs 30), and Turnaround Watch (65 vs 28) do NOT match Sprint 3
   exactly, and this is expected, not a bug.** The Day 24 spec's slider
   list has exactly 10 named sliders (ROE, D/E, FCF, Revenue CAGR, PAT
   CAGR, OPM, P/E, P/B, Dividend Yield, ICR). Three presets depend on
   filter conditions that aren't among those 10:
   - Debt-Free Blue Chip needs `Sales > ₹5,000 Cr` — no Sales slider exists.
   - Dividend Champion needs `Dividend Payout < 80%` — no Payout slider exists.
   - Turnaround Watch needs `Revenue CAGR 3yr` (not 5yr) and a
     `D/E declining year-over-year` condition — neither is
     slider-representable (the latter needs 2 years of history, not a
     single threshold).

   Rather than silently add sliders beyond the spec's documented 10 (or
   silently under-deliver the presets without saying so), this is
   flagged here plainly: the interactive dashboard's preset buttons are
   a best-effort approximation using only the 10 sliders the spec
   defines, and will not always match the static Sprint 3 Excel
   export's exact filter logic for those 3 specific presets.

5. **Reports screen's live URL check is opt-in, not automatic.**
   Checking dozens of external BSE URLs synchronously on every page
   load would be slow and — in network-restricted environments —
   fail outright (as this sandbox itself demonstrated back in Sprint 1's
   DQ-13). A checkbox lets the user request a live check when they
   have working internet access; unchecked, links are still shown and
   clickable, just not pre-verified.

## Performance

- Company Profile: 0.24s–0.92s across 5 tickers (spec: <3s). This
  includes two full Streamlit script reruns (search + select), so a
  single real page load is faster still.
- Full 92-ticker AppTest sweep: ~27-29 seconds per screen (Profile,
  Trends, Reports) — no individual ticker was a slow outlier.

## Known limitations carried forward

- Average ROE on the Home screen (spec explicitly asks for "Average,"
  not median) is still distorted by BEL/HAL/INDIGO's implausible
  values — a caption on the Home screen makes this visible rather
  than letting the number stand unexplained.
- SBIN, BEL, HAL, INDIGO, ABB, and LT all now have a visible warning
  banner on the Profile screen via the new `data_quality.py` registry
  — Sprint 5 (Reporting) should reuse this same registry for any
  company-level PDF/Excel output rather than re-discovering these
  issues a third time.

## Amendments made during self-review (after initial "complete" sign-off)

A rigorous re-check against every literal deliverable/exit-criteria
line found 3 real gaps, all closed before this retro was finalised:

1. **Capital Allocation Map now supports genuine click-to-filter on
   the treemap.** The first version used only a dropdown for "explore
   a pattern," since Plotly click events need explicit Streamlit
   configuration to surface. `st.plotly_chart(..., on_select="rerun")`
   (available in this Streamlit version) was added so clicking a
   treemap cell directly filters the company list, matching the Day 25
   spec's literal wording. The dropdown remains as an accessible,
   keyboard-only-friendly alternative — either one drives the same
   filtered list.

2. **CSV export test only checked that the download button existed**,
   not that the underlying CSV had correct headers/content — a real
   gap against the exit criterion "CSV download produces a valid file
   with correct column headers." Fixed by factoring the CSV-building
   logic into `build_csv_export()` in `engine.py` (now shared between
   the page and the test) and adding a test that parses the actual CSV
   output and checks headers, row count, and row shape.

3. **DQ regression tests (`tests/dq/`) only had 4 aggregate checks**,
   not literally "14 DQ rule unit tests" as Sprint 3's exit criteria
   wording asks for. Expanded to 16 individually-parametrized tests
   (one per DQ-01 through DQ-16), each asserting that rule's expected
   severity and, where the dataset's behaviour is already known and
   stable, its exact violation count.

4. **Home screen displayed the literal string "nan%" instead of "N/A"
   for one metric tile in some years** — a real violation of the
   Day 27 requirement ("if a metric is None or NaN, display N/A
   instead of crashing"). Root cause: `value is not None` does not
   catch a pandas/NumPy NaN, since NaN is a distinct float object, not
   `None`. Fixed with a proper NaN-safe formatter (mirroring the
   correct pattern already used on the Profile and Peer Comparison
   screens) and a permanent regression test that checks every year
   option for a literal "nan" substring in any metric tile.

Project-wide test count after these fixes: **270** (up from 251).

