"""
tests/dashboard/test_pages_apptest.py
========================================
Sprint 4, Day 27 — Integration QA via Streamlit's AppTest framework.
Actually RUNS each page script (headlessly, no browser) and asserts
zero exceptions — this is real verification, not a claim.

Scope in the routine test suite: a smoke test for all 8 pages, plus
the Day 27-specified sample of 10 tickers spanning IT, Financials,
Consumer Staples (proxy for FMCG), Energy, and Healthcare, including
the known edge cases (SBIN: no balance sheet; HAL: implausible ratios;
JIOFIN: <5yr history; ABB/LT: name/description mismatches).

A FULL sweep across all 92 tickers for the Profile, Trend Analysis,
and Annual Reports pages (the 3 ticker-driven screens) was run
separately and is documented in docs/sprint_retros/sprint4_retro.md —
92/92/92 clean, zero exceptions. That full sweep is not re-run on
every `make test` invocation (it adds ~85s for a check already proven
deterministic and already recorded), but the representative sample
here re-verifies the same code path on every run.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGES_DIR = Path(__file__).resolve().parents[2] / "src" / "dashboard" / "pages"

SAMPLE_TICKERS = [
    "HCLTECH", "INFY",           # IT
    "AXISBANK", "BAJAJFINSV",    # Financials
    "BRITANNIA", "DABUR",        # Consumer Staples (FMCG)
    "ADANIENSOL", "ADANIGREEN",  # Energy
    "APOLLOHOSP", "CIPLA",       # Healthcare
    "SBIN",       # edge case: zero balance sheet rows
    "HAL",        # edge case: implausible ROCE/ROE
    "JIOFIN",     # edge case: <5yr history
    "ABB",        # edge case: name/description mismatch
    "LT",         # edge case: about_company is unrelated content
]


def _run_ticker_page(page_file: str, ticker: str):
    at = AppTest.from_file(str(PAGES_DIR / page_file))
    at.run(timeout=30)
    at.text_input[0].set_value(ticker).run(timeout=30)
    if at.exception:
        return at, "exception after search"
    if not at.selectbox:
        return at, None
    at.selectbox[0].select(at.selectbox[0].options[0]).run(timeout=30)
    if at.exception:
        return at, "exception after select"
    return at, None


class TestAllEightPagesSmoke:
    """Every page must at least boot without raising."""

    @pytest.mark.parametrize("page_file", [
        "01_home.py", "02_profile.py", "03_screener.py", "04_peers.py",
        "05_trends.py", "06_sectors.py", "07_capital.py", "08_reports.py",
    ])
    def test_page_boots_without_exception(self, page_file):
        at = AppTest.from_file(str(PAGES_DIR / page_file))
        at.run(timeout=30)
        assert not at.exception, f"{page_file} raised on initial load: {list(at.exception)}"


class TestProfilePageSample:
    @pytest.mark.parametrize("ticker", SAMPLE_TICKERS)
    def test_ticker_loads_without_exception(self, ticker):
        at, failure_stage = _run_ticker_page("02_profile.py", ticker)
        assert failure_stage is None, f"{ticker}: {failure_stage} -> {list(at.exception)}"


class TestTrendsPageSample:
    @pytest.mark.parametrize("ticker", SAMPLE_TICKERS)
    def test_ticker_loads_without_exception(self, ticker):
        at, failure_stage = _run_ticker_page("05_trends.py", ticker)
        assert failure_stage is None, f"{ticker}: {failure_stage} -> {list(at.exception)}"


class TestReportsPageSample:
    @pytest.mark.parametrize("ticker", SAMPLE_TICKERS)
    def test_ticker_loads_without_exception(self, ticker):
        at, failure_stage = _run_ticker_page("08_reports.py", ticker)
        assert failure_stage is None, f"{ticker}: {failure_stage} -> {list(at.exception)}"


class TestScreenerPresetsAndExtremes:
    PRESET_LABELS = ["Quality", "Value", "Growth", "Dividend", "Debt-Free", "Turnaround"]

    @pytest.mark.parametrize("preset_label", PRESET_LABELS)
    def test_preset_button_no_exception(self, preset_label):
        at = AppTest.from_file(str(PAGES_DIR / "03_screener.py"))
        at.run(timeout=30)
        btn = next((b for b in at.button if b.label == preset_label), None)
        assert btn is not None, f"Preset button '{preset_label}' not found"
        btn.click().run(timeout=30)
        assert not at.exception

    def test_default_state_shows_all_92_companies(self):
        at = AppTest.from_file(str(PAGES_DIR / "03_screener.py"))
        at.run(timeout=30)
        text = [m.value for m in at.markdown if "match" in m.value]
        assert text == ["**92 companies match your filters**"]

    def test_all_sliders_at_minimum_no_crash(self):
        at = AppTest.from_file(str(PAGES_DIR / "03_screener.py"))
        at.run(timeout=30)
        for s in at.sidebar.slider:
            s.set_value(s.min).run(timeout=30)
        assert not at.exception

    def test_all_sliders_at_maximum_no_crash(self):
        at = AppTest.from_file(str(PAGES_DIR / "03_screener.py"))
        at.run(timeout=30)
        for s in at.sidebar.slider:
            s.set_value(s.max).run(timeout=30)
        assert not at.exception

    def test_csv_download_button_present(self):
        at = AppTest.from_file(str(PAGES_DIR / "03_screener.py"))
        at.run(timeout=30)
        assert len(at.download_button) == 1
        assert at.download_button[0].label == "\U0001F4E5 Download CSV"

    def test_csv_export_has_correct_headers_and_content(self):
        """
        Verifies the ACTUAL CSV content (not just that a download button
        exists) — AppTest doesn't expose the served file's bytes
        directly, so this calls the exact same build_csv_export()
        function the page itself calls, on the exact same data the
        page would have computed, and parses the result as real CSV.
        """
        import csv
        import io
        import sqlite3

        from composite_score import compute_screener_composite_score
        from engine import SCREENER_DISPLAY_COLUMNS, apply_slider_filters, build_csv_export
        from snapshot import load_snapshot

        DB_PATH = Path(__file__).resolve().parents[2] / "data" / "nifty100.db"
        snap = load_snapshot()
        conn = sqlite3.connect(DB_PATH)
        try:
            snap = snap.set_index("company_id")
            snap["screener_composite_score"] = compute_screener_composite_score(
                snap.reset_index(), conn, sector_relative=False
            ).values
            snap = snap.reset_index()
        finally:
            conn.close()

        result = apply_slider_filters(snap, {})  # no filters = full 92-company universe
        csv_str = build_csv_export(result)

        reader = csv.reader(io.StringIO(csv_str))
        headers = next(reader)
        rows = list(reader)

        expected_headers = [c for c in SCREENER_DISPLAY_COLUMNS if c in result.columns]
        assert headers == expected_headers
        assert len(rows) == 92
        assert all(len(row) == len(headers) for row in rows)  # every row well-formed


class TestPeerComparisonAllGroups:
    @pytest.mark.parametrize("group", [
        "Automobiles", "Consumer Finance", "FMCG", "IT Services", "Life Insurance",
        "Oil & Gas", "Pharmaceuticals", "Power & Utilities", "Private Banks",
        "Public Sector Banks", "Steel",
    ])
    def test_group_loads_without_exception(self, group):
        at = AppTest.from_file(str(PAGES_DIR / "04_peers.py"))
        at.run(timeout=30)
        at.selectbox[0].select(group).run(timeout=30)
        assert not at.exception


class TestHomePageYearSelector:
    @pytest.mark.parametrize("year_label", ["Latest available", "2023-03", "2022-03"])
    def test_year_selection_no_exception(self, year_label):
        at = AppTest.from_file(str(PAGES_DIR / "01_home.py"))
        at.run(timeout=30)
        at.sidebar.selectbox[0].select(year_label).run(timeout=30)
        assert not at.exception

    def test_metrics_change_between_years(self):
        """Confirms the year selector actually drives different values,
        not just that it doesn't crash."""
        at1 = AppTest.from_file(str(PAGES_DIR / "01_home.py"))
        at1.run(timeout=30)
        at1.sidebar.selectbox[0].select("2023-03").run(timeout=30)
        metrics_2023 = [m.value for m in at1.metric]

        at2 = AppTest.from_file(str(PAGES_DIR / "01_home.py"))
        at2.run(timeout=30)
        at2.sidebar.selectbox[0].select("2020-03").run(timeout=30)
        metrics_2020 = [m.value for m in at2.metric]

        assert metrics_2023 != metrics_2020

    def test_no_metric_tile_shows_literal_nan(self):
        """
        Regression test for a real bug found during self-review: a
        `value is not None` check does NOT catch pandas/NumPy NaN (a
        float NaN is a distinct object from None), so a missing metric
        for a given year rendered as the literal string "nan%" instead
        of "N/A". Checks every year option for every metric tile.
        """
        for year_label in ["Latest available", "2024-03", "2023-03", "2022-03", "2021-03", "2020-03", "2019-03"]:
            at = AppTest.from_file(str(PAGES_DIR / "01_home.py"))
            at.run(timeout=30)
            at.sidebar.selectbox[0].select(year_label).run(timeout=30)
            for m in at.metric:
                assert "nan" not in str(m.value).lower(), (
                    f"Year {year_label}: metric tile shows literal NaN: {m.value!r}"
                )
