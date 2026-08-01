"""
tests/dashboard/test_charts.py
=================================
Unit tests for src/dashboard/utils/charts.py.
"""

import pandas as pd
import plotly.graph_objects as go
import charts


class TestSectorDonutChart:
    def test_returns_figure_with_one_pie_trace(self):
        df = pd.DataFrame({"broad_sector": ["IT", "Financials"], "count": [5, 23]})
        fig = charts.sector_donut_chart(df)
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 1
        assert fig.data[0].type == "pie"


class TestRevenueProfitBarChart:
    def test_returns_two_bar_traces(self):
        df = pd.DataFrame({"year": ["2022-03", "2023-03"], "sales": [100, 120], "net_profit": [10, 15]})
        fig = charts.revenue_profit_bar_chart(df)
        assert len(fig.data) == 2
        assert all(t.type == "bar" for t in fig.data)


class TestRoeRoceDualAxisChart:
    def test_returns_two_line_traces(self):
        df = pd.DataFrame({
            "year": ["2022-03", "2023-03"],
            "return_on_equity_pct": [20, 22],
            "return_on_capital_employed_pct": [18, 19],
        })
        fig = charts.roe_roce_dual_axis_chart(df)
        assert len(fig.data) == 2


class TestPeerRadarChart:
    def test_returns_two_scatterpolar_traces(self):
        labels = ["ROE", "ROCE", "NPM", "D/E", "FCF", "PAT", "Rev", "Composite"]
        company_vals = [50, 60, 40, 70, 55, 45, 65, 60]
        peer_avg = [45, 50, 42, 60, 50, 48, 55, 52]
        fig = charts.peer_radar_chart(labels, company_vals, peer_avg, "TCS", "IT Services avg")
        assert len(fig.data) == 2
        assert all(t.type == "scatterpolar" for t in fig.data)

    def test_closes_the_polygon(self):
        labels = ["A", "B", "C"]
        vals = [10, 20, 30]
        fig = charts.peer_radar_chart(labels, vals, vals, "X", "avg")
        assert fig.data[0].theta[0] == fig.data[0].theta[-1]


class TestTrendLineChart:
    def test_handles_missing_metric_gracefully(self):
        df = pd.DataFrame({"year": ["2022-03", "2023-03"], "return_on_equity_pct": [20, 22]})
        fig = charts.trend_line_chart(df, ["return_on_equity_pct", "nonexistent_metric"], "TCS")
        assert len(fig.data) == 1

    def test_no_crash_with_nan_values(self):
        df = pd.DataFrame({"year": ["2022-03", "2023-03", "2024-03"], "roe": [20, None, 25]})
        fig = charts.trend_line_chart(df, ["roe"], "TCS")
        assert isinstance(fig, go.Figure)


class TestCapitalAllocationTreemap:
    def test_returns_treemap_trace(self):
        df = pd.DataFrame({
            "company_id": ["A", "B", "C"],
            "pattern_label": ["Reinvestor", "Reinvestor", "Distress Signal"],
        })
        fig = charts.capital_allocation_treemap(df)
        assert fig.data[0].type == "treemap"
        assert sum(fig.data[0].values) == 3
