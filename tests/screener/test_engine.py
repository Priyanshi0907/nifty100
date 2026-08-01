"""
tests/screener/test_engine.py
================================
Unit tests for the screener filter engine's core logic: single-filter
evaluation (min/max/eq), Financials-sector D/E skip, and the
'Debt Free' == infinite-ICR convention. These use small synthetic
DataFrames rather than the live database, so they run fast and don't
depend on data availability.
"""

import pandas as pd
from engine import _apply_single_filter


def _df(rows):
    return pd.DataFrame(rows)


class TestSingleFilterMin:
    def test_passes_when_above_threshold(self):
        df = _df([{"roe": 20}, {"roe": 10}])
        result = _apply_single_filter(df, {"column": "roe", "direction": "min"}, 15)
        assert result.tolist() == [True, False]

    def test_passes_when_equal_to_threshold(self):
        df = _df([{"roe": 15}])
        result = _apply_single_filter(df, {"column": "roe", "direction": "min"}, 15)
        assert result.tolist() == [True]

    def test_none_value_fails(self):
        df = _df([{"roe": None}])
        result = _apply_single_filter(df, {"column": "roe", "direction": "min"}, 15)
        assert result.tolist() == [False]


class TestSingleFilterMax:
    def test_passes_when_below_threshold(self):
        df = _df([{"pe": 15}, {"pe": 25}])
        result = _apply_single_filter(df, {"column": "pe", "direction": "max"}, 20)
        assert result.tolist() == [True, False]


class TestSingleFilterEq:
    def test_exact_match_passes(self):
        df = _df([{"de": 0.0}, {"de": 0.5}])
        result = _apply_single_filter(df, {"column": "de", "direction": "eq"}, 0)
        assert result.tolist() == [True, False]


class TestFinancialsSkip:
    def test_financials_company_always_passes_de_filter(self):
        df = _df([
            {"de": 8.0, "broad_sector": "Financials"},
            {"de": 8.0, "broad_sector": "Industrials"},
        ])
        result = _apply_single_filter(
            df, {"column": "de", "direction": "max", "skip_financials": True}, 2.0
        )
        assert result.tolist() == [True, False]

    def test_non_financials_still_evaluated_normally(self):
        df = _df([{"de": 0.5, "broad_sector": "Industrials"}])
        result = _apply_single_filter(
            df, {"column": "de", "direction": "max", "skip_financials": True}, 2.0
        )
        assert result.tolist() == [True]


class TestDebtFreeInfiniteICR:
    def test_debt_free_label_passes_any_icr_minimum(self):
        df = _df([{"icr": None, "icr_label": "Debt Free"}])
        result = _apply_single_filter(
            df, {"column": "icr", "direction": "min", "debt_free_is_infinite": True}, 10
        )
        assert result.tolist() == [True]

    def test_na_label_without_debt_free_fails(self):
        df = _df([{"icr": None, "icr_label": "N/A"}])
        result = _apply_single_filter(
            df, {"column": "icr", "direction": "min", "debt_free_is_infinite": True}, 10
        )
        assert result.tolist() == [False]

    def test_numeric_icr_still_evaluated_normally(self):
        df = _df([{"icr": 5.0, "icr_label": "5.00x"}])
        result = _apply_single_filter(
            df, {"column": "icr", "direction": "min", "debt_free_is_infinite": True}, 10
        )
        assert result.tolist() == [False]
