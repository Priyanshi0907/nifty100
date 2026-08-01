"""
tests/kpi/test_ratios.py
==========================
Day 08 — 8 tests: profitability ratios (normal case, zero denominator,
negative equity, OPM cross-check mismatch, plus ROCE/ROA/sector-relative).
Day 09 — 8 tests: leverage & efficiency ratios (D/E debt-free, ICR
interest=0, ICR label, high D/E flag, plus net debt/asset turnover).
"""

import pytest
from ratios import (
    apply_sector_relative_roce_band,
    asset_turnover,
    debt_to_equity,
    ebit,
    high_leverage_flag,
    icr_label,
    icr_risk_flag,
    interest_coverage_ratio,
    net_debt,
    net_profit_margin,
    opm_cross_check,
    operating_profit_margin,
    return_on_assets,
    return_on_capital_employed,
    return_on_equity,
)


# ---------------------------------------------------------------------
# Day 08 — Profitability Ratios (8 tests)
# ---------------------------------------------------------------------

class TestProfitabilityRatios:

    def test_npm_normal_case(self):
        assert net_profit_margin(net_profit=100, sales=1000) == pytest.approx(10.0)

    def test_npm_zero_sales_returns_none(self):
        assert net_profit_margin(net_profit=100, sales=0) is None

    def test_opm_normal_case(self):
        assert operating_profit_margin(operating_profit=215, sales=1000) == pytest.approx(21.5)

    def test_opm_cross_check_mismatch_detected(self):
        diff = opm_cross_check(computed_opm=21.5, reported_opm_percentage=19.8)
        assert diff == pytest.approx(1.7)
        assert diff > 1.0  # would trigger the DQ-style warning

    def test_opm_cross_check_within_tolerance(self):
        diff = opm_cross_check(computed_opm=21.5, reported_opm_percentage=21.4)
        assert diff <= 1.0

    def test_roe_normal_case(self):
        assert return_on_equity(net_profit=100, equity_capital=10, reserves=490) == pytest.approx(20.0)

    def test_roe_negative_equity_returns_none(self):
        assert return_on_equity(net_profit=100, equity_capital=10, reserves=-60) is None

    def test_roe_zero_equity_returns_none(self):
        assert return_on_equity(net_profit=100, equity_capital=0, reserves=0) is None

    def test_roce_normal_case(self):
        ebit_val = ebit(operating_profit=300, depreciation=50)
        assert ebit_val == 250
        roce = return_on_capital_employed(ebit_val, equity_capital=100, reserves=400, borrowings=500)
        assert roce == pytest.approx(25.0)

    def test_roa_zero_assets_returns_none(self):
        assert return_on_assets(net_profit=100, total_assets=0) is None

    def test_sector_relative_roce_band_for_financials(self):
        band = apply_sector_relative_roce_band(roce_pct=18, is_financials_sector=True, sector_median_roce=15)
        assert band == "Above Sector Median"

    def test_universal_roce_band_for_non_financials(self):
        band = apply_sector_relative_roce_band(roce_pct=30, is_financials_sector=False)
        assert band == "Excellent"


# ---------------------------------------------------------------------
# Day 09 — Leverage & Efficiency Ratios (8 tests)
# ---------------------------------------------------------------------

class TestLeverageEfficiencyRatios:

    def test_de_debt_free_returns_zero(self):
        assert debt_to_equity(borrowings=0, equity_capital=100, reserves=400) == 0

    def test_de_normal_case(self):
        assert debt_to_equity(borrowings=250, equity_capital=100, reserves=400) == pytest.approx(0.5)

    def test_de_negative_equity_with_debt_returns_none(self):
        assert debt_to_equity(borrowings=100, equity_capital=10, reserves=-60) is None

    def test_high_leverage_flag_triggers_for_non_financials(self):
        assert high_leverage_flag(de_ratio=6.2, is_financials_sector=False) is True

    def test_high_leverage_flag_suppressed_for_financials(self):
        assert high_leverage_flag(de_ratio=6.2, is_financials_sector=True) is False

    def test_icr_interest_zero_returns_none(self):
        assert interest_coverage_ratio(operating_profit=500, other_income=20, interest=0) is None

    def test_icr_label_debt_free(self):
        assert icr_label(None, interest=0) == "Debt Free"

    def test_icr_label_na_when_missing_data(self):
        # ICR is None because operating_profit/interest data is missing,
        # NOT because the company is genuinely debt-free.
        assert icr_label(None, interest=None) == "N/A"

    def test_icr_label_numeric(self):
        assert icr_label(4.5) == "4.50x"

    def test_icr_risk_flag_low_coverage(self):
        assert icr_risk_flag(1.2) is True

    def test_icr_risk_flag_debt_free_never_at_risk(self):
        assert icr_risk_flag(None) is False

    def test_net_debt_positive_when_debt_exceeds_investments(self):
        assert net_debt(borrowings=500, investments=100) == 400

    def test_asset_turnover_zero_assets_returns_none(self):
        assert asset_turnover(sales=1000, total_assets=0) is None

    def test_asset_turnover_normal_case(self):
        assert asset_turnover(sales=1000, total_assets=500) == pytest.approx(2.0)
