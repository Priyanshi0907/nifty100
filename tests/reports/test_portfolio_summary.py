"""Sprint 5, Day 35 — tests for src/reports/portfolio_summary.py."""

from portfolio_summary import trend_arrow, FLAT_THRESHOLD_PCT


class TestTrendArrowHigherIsBetter:
    def test_increase_is_improvement(self):
        glyph, color = trend_arrow(latest_val=20.0, prior_val=15.0, higher_is_better=True)
        assert glyph == "^"

    def test_decrease_is_decline(self):
        glyph, color = trend_arrow(latest_val=10.0, prior_val=15.0, higher_is_better=True)
        assert glyph == "v"

    def test_small_change_is_flat(self):
        glyph, color = trend_arrow(latest_val=15.1, prior_val=15.0, higher_is_better=True)
        assert glyph == "-"


class TestTrendArrowLowerIsBetter:
    def test_decrease_is_improvement_for_de(self):
        # D/E: lower is better, so a decrease should be an "up" (improved) arrow.
        glyph, color = trend_arrow(latest_val=0.5, prior_val=1.0, higher_is_better=False)
        assert glyph == "^"

    def test_increase_is_decline_for_de(self):
        glyph, color = trend_arrow(latest_val=1.5, prior_val=1.0, higher_is_better=False)
        assert glyph == "v"


class TestTrendArrowEdgeCases:
    def test_missing_latest_returns_flat(self):
        glyph, color = trend_arrow(latest_val=None, prior_val=10.0, higher_is_better=True)
        assert glyph == "-"

    def test_missing_prior_returns_flat(self):
        glyph, color = trend_arrow(latest_val=10.0, prior_val=None, higher_is_better=True)
        assert glyph == "-"

    def test_prior_zero_no_crash(self):
        glyph, color = trend_arrow(latest_val=5.0, prior_val=0.0, higher_is_better=True)
        assert glyph in ("^", "v", "-")

    def test_exactly_at_flat_threshold(self):
        # 2% change exactly should count as flat (<=), not a direction.
        prior = 100.0
        latest = prior * (1 + FLAT_THRESHOLD_PCT / 100)
        glyph, color = trend_arrow(latest_val=latest, prior_val=prior, higher_is_better=True)
        assert glyph == "-"
