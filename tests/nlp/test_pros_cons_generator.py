"""Sprint 5, Day 30 — tests for src/nlp/pros_cons_generator.py."""

import pandas as pd
import pytest

from pros_cons_generator import (
    CompanyData,
    CONFIDENCE_THRESHOLD,
    _last_n,
    _strictly_decreasing,
    _strictly_increasing,
    pro_1_roe_sustained,
    pro_3_debt_free,
    con_1_high_de,
    con_4_net_loss,
)


def _ratios_df(**cols):
    return pd.DataFrame(cols)


def _make_company(ratios=None, pl=None, bs=None, sector=None, dividend_yield_pct=None):
    empty = pd.DataFrame({"year": [], "return_on_equity_pct": []})
    return CompanyData(
        company_id="TEST",
        ratios=ratios if ratios is not None else empty,
        pl=pl if pl is not None else pd.DataFrame({"year": [], "net_profit": [], "sales": []}),
        bs=bs if bs is not None else pd.DataFrame({"year": [], "total_assets": [], "borrowings": []}),
        sector=sector,
        dividend_yield_pct=dividend_yield_pct,
    )


class TestHelpers:
    def test_last_n_insufficient_returns_none(self):
        assert _last_n(pd.Series([1, 2]), 3) is None

    def test_last_n_exact(self):
        assert _last_n(pd.Series([1, 2, 3]), 3) == [1, 2, 3]

    def test_strictly_increasing_true(self):
        assert _strictly_increasing([1, 2, 3]) is True

    def test_strictly_increasing_false_on_tie(self):
        assert _strictly_increasing([1, 2, 2]) is False

    def test_strictly_decreasing_true(self):
        assert _strictly_decreasing([5, 3, 1]) is True


class TestProRule1RoeSustained:
    def test_fires_when_roe_above_20_for_3_years(self):
        d = _make_company(ratios=_ratios_df(year=[2021, 2022, 2023], return_on_equity_pct=[22, 25, 30]))
        result = pro_1_roe_sustained(d)
        assert result is not None
        confidence, text = result
        assert confidence > CONFIDENCE_THRESHOLD
        assert "return on equity" in text.lower()

    def test_does_not_fire_when_one_year_below_threshold(self):
        d = _make_company(ratios=_ratios_df(year=[2021, 2022, 2023], return_on_equity_pct=[22, 15, 30]))
        assert pro_1_roe_sustained(d) is None

    def test_does_not_fire_with_insufficient_history(self):
        d = _make_company(ratios=_ratios_df(year=[2022, 2023], return_on_equity_pct=[25, 30]))
        assert pro_1_roe_sustained(d) is None


class TestProRule3DebtFree:
    def test_fires_when_de_exactly_zero(self):
        d = _make_company(ratios=_ratios_df(year=[2023], debt_to_equity=[0]))
        assert pro_3_debt_free(d) is not None

    def test_does_not_fire_when_de_positive(self):
        d = _make_company(ratios=_ratios_df(year=[2023], debt_to_equity=[0.5]))
        assert pro_3_debt_free(d) is None


class TestConRule1HighDebtToEquity:
    def test_fires_for_non_financial_high_leverage(self):
        d = _make_company(ratios=_ratios_df(year=[2023], debt_to_equity=[3.0]), sector="Industrials")
        result = con_1_high_de(d)
        assert result is not None

    def test_suppressed_for_financials_sector(self):
        d = _make_company(ratios=_ratios_df(year=[2023], debt_to_equity=[6.0]), sector="Financials")
        assert con_1_high_de(d) is None

    def test_does_not_fire_below_threshold(self):
        d = _make_company(ratios=_ratios_df(year=[2023], debt_to_equity=[1.0]), sector="Industrials")
        assert con_1_high_de(d) is None


class TestConRule4NetLoss:
    def test_fires_on_negative_net_profit(self):
        d = _make_company(pl=pd.DataFrame({"year": [2023], "net_profit": [-500], "sales": [10000]}))
        assert con_4_net_loss(d) is not None

    def test_does_not_fire_on_positive_net_profit(self):
        d = _make_company(pl=pd.DataFrame({"year": [2023], "net_profit": [500], "sales": [10000]}))
        assert con_4_net_loss(d) is None


class TestLoadCompanyDataExcludesPhantomLatestRow:
    """
    Regression test for the bug fixed alongside cashflow_intelligence.py
    and tearsheet.py: a company-year with a balance-sheet-only interim
    filing (no matching P&L/cashflow row) must not be picked as the
    "latest" ratios row — it would make CompanyData.latest.get(...)
    return NaN for every P&L-derived field even though a real, complete
    prior year exists.
    """

    def test_phantom_row_excluded_from_latest(self):
        import sqlite3

        from pros_cons_generator import load_company_data

        conn = sqlite3.connect(":memory:")
        conn.execute("""CREATE TABLE financial_ratios (
            company_id TEXT, year TEXT, return_on_equity_pct REAL, net_profit_margin_pct REAL,
            operating_profit_margin_pct REAL, debt_to_equity REAL, free_cash_flow_cr REAL,
            revenue_cagr_5yr REAL, pat_cagr_5yr REAL, eps_cagr_5yr REAL, interest_coverage REAL,
            icr_label TEXT, icr_risk_flag INTEGER, return_on_capital_employed_pct REAL,
            dividend_payout_ratio_pct REAL, net_debt_cr REAL, earnings_per_share REAL,
            composite_quality_score REAL
        )""")
        conn.execute("""CREATE TABLE profitandloss (company_id TEXT, year TEXT, net_profit REAL, sales REAL,
            operating_profit REAL)""")
        conn.execute("CREATE TABLE balancesheet (company_id TEXT, year TEXT, total_assets REAL, borrowings REAL)")
        conn.execute("CREATE TABLE sectors (company_id TEXT, broad_sector TEXT)")
        conn.execute("CREATE TABLE companies (id TEXT)")
        conn.execute("CREATE TABLE market_cap (company_id TEXT, year TEXT, dividend_yield_pct REAL)")

        # Real FY2024-03 row (complete) + a phantom FY2024-09 interim row (only D/E populated).
        conn.execute(
            "INSERT INTO financial_ratios (company_id, year, return_on_equity_pct, net_profit_margin_pct, debt_to_equity) "
            "VALUES ('X', '2024-03', 25.0, 20.0, 0.5)"
        )
        conn.execute(
            "INSERT INTO financial_ratios (company_id, year, debt_to_equity) VALUES ('X', '2024-09', 0.6)"
        )
        conn.execute("INSERT INTO companies (id) VALUES ('X')")
        conn.execute("INSERT INTO market_cap (company_id, year, dividend_yield_pct) VALUES ('X', '2024-03', 1.0)")
        conn.commit()

        data = load_company_data(conn)
        latest = data["X"].latest
        assert latest["year"] == "2024-03"
        assert latest["return_on_equity_pct"] == 25.0
