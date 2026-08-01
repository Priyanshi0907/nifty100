"""Sprint 5, Day 33/34 — tests for src/reports/tearsheet.py pure functions."""

import pandas as pd

from tearsheet import clean_company_name, compute_kpi_tiles


class TestCleanCompanyName:
    def test_plain_name_unchanged(self):
        assert clean_company_name("Tata Consultancy Services Ltd") == "Tata Consultancy Services Ltd"

    def test_strips_embedded_subtitle(self):
        raw = "Asian Paints\nIndian Multi-National Paint and Coating Manufacturing Company"
        assert clean_company_name(raw) == "Asian Paints"

    def test_strips_trailing_newline(self):
        assert clean_company_name("Reliance Industries Ltd\n") == "Reliance Industries Ltd"

    def test_strips_whitespace(self):
        assert clean_company_name("  Hero MotoCorp Ltd  ") == "Hero MotoCorp Ltd"


class TestComputeKpiTiles:
    def test_returns_six_tiles(self):
        bundle = {"ratios": pd.DataFrame({
            "year": [2023], "return_on_equity_pct": [20.0], "return_on_capital_employed_pct": [15.0],
            "net_profit_margin_pct": [12.0], "debt_to_equity": [0.5], "revenue_cagr_5yr": [10.0],
            "free_cash_flow_cr": [500.0],
        })}
        tiles = compute_kpi_tiles(bundle)
        assert len(tiles) == 6
        labels = [t[0] for t in tiles]
        assert labels == ["ROE", "ROCE", "Net Profit Margin", "D/E", "Revenue CAGR 5yr", "FCF (latest yr)"]

    def test_empty_ratios_returns_na_tiles(self):
        bundle = {"ratios": pd.DataFrame({"year": [], "return_on_equity_pct": []})}
        tiles = compute_kpi_tiles(bundle)
        assert len(tiles) == 6
        assert all(v == "N/A" for _, v in tiles)

    def test_null_metric_shows_na(self):
        bundle = {"ratios": pd.DataFrame({
            "year": [2023], "return_on_equity_pct": [None], "return_on_capital_employed_pct": [15.0],
            "net_profit_margin_pct": [12.0], "debt_to_equity": [0.5], "revenue_cagr_5yr": [10.0],
            "free_cash_flow_cr": [500.0],
        })}
        tiles = compute_kpi_tiles(bundle)
        roe_tile = dict(tiles)["ROE"]
        assert roe_tile == "N/A"
