"""
tests/dashboard/test_metrics.py
==================================
Unit tests for src/dashboard/utils/metrics.py.
"""

import metrics


class TestComputeHomeSummary:
    def test_returns_all_6_tiles(self):
        summary = metrics.compute_home_summary()
        expected_keys = {
            "avg_roe", "median_pe", "median_de", "total_companies",
            "median_revenue_cagr_5yr", "debt_free_count",
        }
        assert set(summary.keys()) == expected_keys

    def test_total_companies_is_92(self):
        summary = metrics.compute_home_summary()
        assert summary["total_companies"] == 92

    def test_debt_free_count_is_non_negative_int(self):
        summary = metrics.compute_home_summary()
        assert isinstance(summary["debt_free_count"], int)
        assert summary["debt_free_count"] >= 0

    def test_unknown_year_falls_back_gracefully(self):
        summary = metrics.compute_home_summary(year="1999-03")
        assert summary["total_companies"] == 92


class TestSectorBreakdown:
    def test_covers_all_sectors(self):
        df = metrics.sector_breakdown()
        assert df["count"].sum() == 92


class TestTop5ByCompositeScore:
    def test_returns_exactly_5_rows(self):
        top5 = metrics.top5_by_composite_score()
        assert len(top5) == 5

    def test_sorted_descending(self):
        top5 = metrics.top5_by_composite_score()
        scores = top5["composite_quality_score"].tolist()
        assert scores == sorted(scores, reverse=True)
