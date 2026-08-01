"""
tests/dashboard/test_db.py
=============================
Unit tests for src/dashboard/utils/db.py — the shared cached data
loader.
"""

import pandas as pd
import db


class TestGetCompanies:
    def test_returns_92_companies(self):
        assert len(db.get_companies()) == 92

    def test_has_sector_columns(self):
        df = db.get_companies()
        assert "broad_sector" in df.columns
        assert "sub_sector" in df.columns


class TestGetRatios:
    def test_known_ticker_returns_rows(self):
        df = db.get_ratios("TCS")
        assert len(df) > 0

    def test_unknown_ticker_returns_empty_not_exception(self):
        df = db.get_ratios("NOTATICKER")
        assert isinstance(df, pd.DataFrame)
        assert df.empty

    def test_year_filter_narrows_result(self):
        all_years = db.get_ratios("TCS")
        one_year = db.get_ratios("TCS", year=all_years.iloc[0]["year"])
        assert len(one_year) <= len(all_years)


class TestGetPeers:
    def test_known_group_returns_members(self):
        df = db.get_peers("IT Services")
        assert len(df) == 5

    def test_unknown_group_returns_empty_not_exception(self):
        df = db.get_peers("Not A Real Group")
        assert isinstance(df, pd.DataFrame)
        assert df.empty

    def test_benchmark_flag_present(self):
        df = db.get_peers("IT Services")
        assert "is_benchmark" in df.columns
        assert (df["is_benchmark"] == 1).sum() == 1


class TestSearchCompanies:
    def test_ticker_search(self):
        results = db.search_companies("TCS")
        assert "TCS" in results["id"].tolist()

    def test_name_search_case_insensitive(self):
        results = db.search_companies("tata consultancy")
        assert "TCS" in results["id"].tolist()

    def test_no_match_returns_empty_not_exception(self):
        results = db.search_companies("ZZZNOTHINGMATCHESTHIS")
        assert isinstance(results, pd.DataFrame)
        assert results.empty

    def test_empty_query_returns_empty(self):
        results = db.search_companies("")
        assert results.empty


class TestSBINEdgeCase:
    """SBIN has zero balance sheet rows (Sprint 3 finding) — every
    dashboard data function must handle it without raising."""

    def test_get_ratios_sbin_no_crash(self):
        df = db.get_ratios("SBIN")
        assert isinstance(df, pd.DataFrame)

    def test_get_bs_sbin_returns_empty_not_exception(self):
        df = db.get_bs("SBIN")
        assert isinstance(df, pd.DataFrame)
        assert df.empty

    def test_sbin_in_peer_comparison_no_crash(self):
        df = db.get_peers("Public Sector Banks")
        assert "SBIN" in df["company_id"].tolist()


class TestCapitalAllocation:
    def test_returns_dataframe(self):
        df = db.get_capital_allocation()
        assert isinstance(df, pd.DataFrame)
        assert not df.empty
        assert "pattern_label" in df.columns
