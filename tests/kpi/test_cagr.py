"""
tests/kpi/test_cagr.py
========================
Day 10 — 10 tests: normal CAGR, all 6 edge-case flags, plus
cagr_for_windows integration checks.
"""

import pytest
from cagr import (
    FLAG_BOTH_NEGATIVE,
    FLAG_DECLINE_TO_LOSS,
    FLAG_INSUFFICIENT,
    FLAG_TURNAROUND,
    FLAG_ZERO_BASE,
    cagr_for_windows,
    compute_cagr,
)


class TestComputeCagr:

    def test_normal_cagr(self):
        # 100 -> 161.05 over 5 years ~= 10%
        value, flag = compute_cagr(start_value=100, end_value=161.05, n_years=5)
        assert flag is None
        assert value == pytest.approx(10.0, abs=0.1)

    def test_normal_cagr_matches_reference_example(self):
        # From the project doc's own test reference: base=100, end=161, n=5 -> ~10.0%
        value, flag = compute_cagr(start_value=100, end_value=161, n_years=5)
        assert flag is None
        assert value == pytest.approx(10.0, abs=0.2)

    def test_decline_to_loss_flag(self):
        value, flag = compute_cagr(start_value=100, end_value=-50, n_years=3)
        assert value is None
        assert flag == FLAG_DECLINE_TO_LOSS

    def test_turnaround_flag(self):
        value, flag = compute_cagr(start_value=-100, end_value=200, n_years=5)
        assert value is None
        assert flag == FLAG_TURNAROUND

    def test_both_negative_flag(self):
        value, flag = compute_cagr(start_value=-100, end_value=-50, n_years=3)
        assert value is None
        assert flag == FLAG_BOTH_NEGATIVE

    def test_zero_base_flag(self):
        value, flag = compute_cagr(start_value=0, end_value=500, n_years=5)
        assert value is None
        assert flag == FLAG_ZERO_BASE

    def test_insufficient_data_none_values(self):
        value, flag = compute_cagr(start_value=None, end_value=500, n_years=5)
        assert value is None
        assert flag == FLAG_INSUFFICIENT

    def test_insufficient_data_zero_years(self):
        value, flag = compute_cagr(start_value=100, end_value=200, n_years=0)
        assert value is None
        assert flag == FLAG_INSUFFICIENT

    def test_cagr_for_windows_insufficient_history(self):
        # Only 2 years of data -> 3/5/10yr windows all INSUFFICIENT
        pairs = [("2022-03", 100), ("2023-03", 120)]
        results = cagr_for_windows(pairs, windows=(3, 5, 10))
        for w in (3, 5, 10):
            assert results[w][0] is None
            assert results[w][1] == FLAG_INSUFFICIENT

    def test_cagr_for_windows_computes_3yr_with_4_years_history(self):
        pairs = [("2020-03", 100), ("2021-03", 110), ("2022-03", 121), ("2023-03", 133.1)]
        results = cagr_for_windows(pairs, windows=(3,))
        value, flag = results[3]
        assert flag is None
        assert value == pytest.approx(10.0, abs=0.1)
