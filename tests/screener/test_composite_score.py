"""
tests/screener/test_composite_score.py
=========================================
Unit tests for the winsorisation and weighted-average helpers used by
the Day 17 screener composite score.
"""

import numpy as np
import pandas as pd
from composite_score import _weighted_average, _winsorized_scale


class TestWinsorizedScale:
    def test_scales_to_0_100_range(self):
        series = pd.Series([0, 25, 50, 75, 100])
        scaled = _winsorized_scale(series, p_low=0, p_high=100)
        assert scaled.min() == 0
        assert scaled.max() == 100

    def test_extreme_outlier_is_capped(self):
        series = pd.Series([1, 2, 3, 4, 5, 1000])
        scaled = _winsorized_scale(series)
        assert scaled.max() == 100
        assert scaled.iloc[-1] == scaled.max()

    def test_all_null_returns_all_none(self):
        series = pd.Series([None, None, None])
        scaled = _winsorized_scale(series)
        assert scaled.isna().all()

    def test_constant_series_returns_50(self):
        series = pd.Series([5, 5, 5, 5])
        scaled = _winsorized_scale(series)
        assert (scaled == 50.0).all()


class TestWeightedAverage:
    def test_full_weights_when_all_present(self):
        s1 = pd.Series([100.0, 0.0])
        s2 = pd.Series([0.0, 100.0])
        result = _weighted_average([(s1, 0.5), (s2, 0.5)])
        assert result.tolist() == [50.0, 50.0]

    def test_renormalises_when_component_missing(self):
        s1 = pd.Series([100.0, 80.0])
        s2 = pd.Series([0.0, np.nan])
        result = _weighted_average([(s1, 0.5), (s2, 0.5)])
        assert result.iloc[0] == 50.0
        assert result.iloc[1] == 80.0
