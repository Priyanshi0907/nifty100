"""
tests/peer/test_peer.py
=========================
Unit tests for the peer percentile engine's core ranking logic.
"""

import pandas as pd
from peer import _percent_rank


class TestPercentRank:
    def test_ascending_rank_basic(self):
        series = pd.Series([10, 20, 30, 40, 50])
        result = _percent_rank(series)
        assert result.tolist() == [0.0, 0.25, 0.5, 0.75, 1.0]

    def test_highest_value_gets_percentile_1(self):
        series = pd.Series([5, 50, 10])
        result = _percent_rank(series)
        assert result.iloc[1] == 1.0  # the 50 is the max

    def test_single_member_group_gets_percentile_1(self):
        series = pd.Series([42.0])
        result = _percent_rank(series)
        assert result.tolist() == [1.0]

    def test_nan_stays_nan(self):
        series = pd.Series([10, None, 30])
        result = _percent_rank(series)
        assert pd.isna(result.iloc[1])

    def test_tied_values_get_min_rank_method(self):
        series = pd.Series([10, 10, 20])
        result = _percent_rank(series)
        # both 10s tie for rank 1 (min method) -> percentile 0.0
        assert result.iloc[0] == 0.0
        assert result.iloc[1] == 0.0
        assert result.iloc[2] == 1.0

    def test_de_inversion_lower_is_better(self):
        """D/E inversion: (1 - percent_rank) so lower raw D/E -> higher percentile."""
        de_values = pd.Series([0.1, 0.5, 2.0])  # company A has lowest (best) D/E
        raw_rank = _percent_rank(de_values)
        inverted = raw_rank.apply(lambda v: 1 - v)
        # Company with de=0.1 (lowest) should get the HIGHEST inverted percentile
        assert inverted.iloc[0] == 1.0
        assert inverted.iloc[2] == 0.0
