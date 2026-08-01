"""
tests/kpi/test_valuation.py
==============================
Sprint 4, Day 26 — unit tests for src/analytics/valuation.py.
"""

import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from valuation import CAUTION_MULTIPLIER, DISCOUNT_MULTIPLIER, compute_valuation

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"


@pytest.fixture(scope="module")
def valuation_df():
    conn = sqlite3.connect(DB_PATH)
    try:
        df = compute_valuation(conn)
    finally:
        conn.close()
    return df


class TestValuationCompleteness:
    def test_returns_92_rows(self, valuation_df):
        assert len(valuation_df) == 92

    def test_required_columns_present(self, valuation_df):
        expected = {
            "company_id", "company_name", "sector", "PE", "PB", "EV_EBITDA",
            "FCF_yield_pct", "5yr_median_PE", "sector_median_PE",
            "PE_vs_sector_median_pct", "flag",
        }
        assert expected.issubset(set(valuation_df.columns))

    def test_no_duplicate_companies(self, valuation_df):
        assert valuation_df["company_id"].duplicated().sum() == 0


class TestFlagLogic:
    def test_every_row_has_a_flag(self, valuation_df):
        assert valuation_df["flag"].isna().sum() == 0
        assert set(valuation_df["flag"].unique()).issubset({"Caution", "Discount", "Fair", "N/A"})

    def test_caution_flag_exceeds_threshold(self, valuation_df):
        caution = valuation_df[valuation_df["flag"] == "Caution"]
        for _, row in caution.iterrows():
            if pd.notna(row["PE"]) and pd.notna(row["sector_median_PE"]) and row["sector_median_PE"] != 0:
                assert row["PE"] > row["sector_median_PE"] * CAUTION_MULTIPLIER

    def test_discount_flag_below_threshold(self, valuation_df):
        discount = valuation_df[valuation_df["flag"] == "Discount"]
        for _, row in discount.iterrows():
            if pd.notna(row["PE"]) and pd.notna(row["sector_median_PE"]) and row["sector_median_PE"] != 0:
                assert row["PE"] < row["sector_median_PE"] * DISCOUNT_MULTIPLIER

    def test_fair_flag_within_band(self, valuation_df):
        fair = valuation_df[valuation_df["flag"] == "Fair"]
        for _, row in fair.iterrows():
            if pd.notna(row["PE"]) and pd.notna(row["sector_median_PE"]) and row["sector_median_PE"] != 0:
                med = row["sector_median_PE"]
                assert med * DISCOUNT_MULTIPLIER <= row["PE"] <= med * CAUTION_MULTIPLIER


class TestFCFYield:
    def test_fcf_yield_matches_manual_calc_for_one_company(self, valuation_df):
        row = valuation_df[valuation_df["company_id"] == "TCS"].iloc[0]
        conn = sqlite3.connect(DB_PATH)
        try:
            mc = pd.read_sql(
                "SELECT market_cap_crore FROM market_cap WHERE company_id='TCS' ORDER BY year DESC LIMIT 1", conn
            ).iloc[0]["market_cap_crore"]
            fr = pd.read_sql(
                "SELECT free_cash_flow_cr FROM financial_ratios WHERE company_id='TCS' "
                "AND free_cash_flow_cr IS NOT NULL ORDER BY year DESC LIMIT 1", conn
            ).iloc[0]["free_cash_flow_cr"]
        finally:
            conn.close()
        expected = fr / mc * 100
        assert row["FCF_yield_pct"] == pytest.approx(expected, rel=0.01)


class TestSBINHandledGracefully:
    def test_sbin_present_in_output(self, valuation_df):
        assert "SBIN" in valuation_df["company_id"].tolist()
