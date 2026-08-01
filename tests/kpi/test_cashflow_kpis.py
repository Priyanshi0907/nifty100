"""
tests/kpi/test_cashflow_kpis.py
==================================
Day 11 tests: FCF, CFO quality score, CapEx intensity, FCF conversion,
and the 8-pattern capital allocation classifier (all 8 sign
combinations, including the doc-gap pattern we added).
"""

import pytest
from cashflow_kpis import (
    capex_intensity,
    capex_intensity_label,
    cfo_quality_label,
    cfo_quality_score,
    classify_capital_allocation,
    fcf_conversion_rate,
    free_cash_flow,
)


class TestCashFlowKpis:

    def test_fcf_normal_case(self):
        assert free_cash_flow(operating_activity=500, investing_activity=-200) == 300

    def test_fcf_negative_allowed(self):
        assert free_cash_flow(operating_activity=100, investing_activity=-300) == -200

    def test_cfo_quality_score_high_quality(self):
        score = cfo_quality_score(cfo_values=[120, 130, 110], pat_values=[100, 100, 100])
        assert score == pytest.approx(1.2)
        assert cfo_quality_label(score) == "High Quality Earnings"

    def test_cfo_quality_score_accrual_risk(self):
        score = cfo_quality_score(cfo_values=[30, 40], pat_values=[100, 100])
        assert score == pytest.approx(0.35)
        assert cfo_quality_label(score) == "Accrual Risk"

    def test_cfo_quality_score_none_when_all_pat_zero(self):
        assert cfo_quality_score(cfo_values=[50, 60], pat_values=[0, 0]) is None

    def test_capex_intensity_asset_light(self):
        intensity = capex_intensity(investing_activity=-20, sales=1000)
        assert intensity == pytest.approx(2.0)
        assert capex_intensity_label(intensity) == "Asset Light"

    def test_capex_intensity_capital_intensive(self):
        intensity = capex_intensity(investing_activity=-150, sales=1000)
        assert intensity == pytest.approx(15.0)
        assert capex_intensity_label(intensity) == "Capital Intensive"

    def test_capex_intensity_zero_sales_returns_none(self):
        assert capex_intensity(investing_activity=-50, sales=0) is None

    def test_fcf_conversion_rate_normal(self):
        rate = fcf_conversion_rate(fcf=300, operating_profit=500)
        assert rate == pytest.approx(60.0)

    def test_fcf_conversion_rate_zero_operating_profit_returns_none(self):
        assert fcf_conversion_rate(fcf=300, operating_profit=0) is None


class TestCapitalAllocationClassifier:
    """Covers all 8 sign(CFO, CFI, CFF) combinations."""

    def test_reinvestor_pattern(self):
        _, _, _, label = classify_capital_allocation(cfo=500, cfi=-200, cff=-100, dividend_payout_pct=15)
        assert label == "Reinvestor"

    def test_shareholder_returns_pattern(self):
        _, _, _, label = classify_capital_allocation(cfo=500, cfi=-100, cff=-250, dividend_payout_pct=55)
        assert label == "Shareholder Returns"

    def test_liquidating_assets_pattern(self):
        _, _, _, label = classify_capital_allocation(cfo=200, cfi=300, cff=-100)
        assert label == "Liquidating Assets"

    def test_distress_signal_pattern(self):
        _, _, _, label = classify_capital_allocation(cfo=-200, cfi=100, cff=300)
        assert label == "Distress Signal"

    def test_growth_funded_by_debt_pattern(self):
        _, _, _, label = classify_capital_allocation(cfo=-100, cfi=-400, cff=600)
        assert label == "Growth Funded by Debt"

    def test_cash_accumulator_pattern(self):
        _, _, _, label = classify_capital_allocation(cfo=500, cfi=100, cff=50)
        assert label == "Cash Accumulator"

    def test_pre_revenue_pattern(self):
        _, _, _, label = classify_capital_allocation(cfo=-100, cfi=-50, cff=-30)
        assert label == "Pre-Revenue"

    def test_mixed_pattern(self):
        _, _, _, label = classify_capital_allocation(cfo=300, cfi=-100, cff=50)
        assert label == "Mixed"

    def test_downsizing_pattern_gap_fill(self):
        # (-, +, -): not named in the source doc; we added this label
        # for full 8-combination coverage.
        _, _, _, label = classify_capital_allocation(cfo=-50, cfi=200, cff=-100)
        assert label == "Downsizing / Deleveraging via Asset Sales"

    def test_signs_returned_correctly(self):
        cfo_sign, cfi_sign, cff_sign, _ = classify_capital_allocation(cfo=500, cfi=-200, cff=-100)
        assert (cfo_sign, cfi_sign, cff_sign) == ("+", "-", "-")


class TestMissingCashflowDataRegression:
    """
    Sprint 5 bug fix regression: a company-year with no actual
    cashflow-statement row (CFO/CFI/CFF all None) must NOT be
    classified as a real pattern like 'Pre-Revenue' — it must be
    explicitly labelled 'No Data'. See cashflow_kpis._sign() docstring.
    """

    def test_all_none_returns_no_data(self):
        _, _, _, label = classify_capital_allocation(cfo=None, cfi=None, cff=None)
        assert label == "No Data"

    def test_partial_none_returns_no_data(self):
        # Only CFO known; CFI/CFF missing — still can't classify.
        _, _, _, label = classify_capital_allocation(cfo=200, cfi=None, cff=-50)
        assert label == "No Data"

    def test_all_none_does_not_fabricate_negative_signs(self):
        cfo_sign, cfi_sign, cff_sign, label = classify_capital_allocation(cfo=None, cfi=None, cff=None)
        assert (cfo_sign, cfi_sign, cff_sign) == ("N/A", "N/A", "N/A")
        assert label != "Pre-Revenue"

    def test_nan_treated_same_as_none(self):
        # Reproduces the real pipeline path: pandas coerces None to
        # numpy NaN when a mixed-type list of records becomes a
        # DataFrame column, so `x is None` alone would miss this.
        import numpy as np
        _, _, _, label = classify_capital_allocation(cfo=np.nan, cfi=np.nan, cff=np.nan)
        assert label == "No Data"
