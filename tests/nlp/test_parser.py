"""Sprint 5, Day 29 — tests for src/nlp/parser.py."""

from parser import parse_period_value


class TestNumericPeriod:
    def test_ten_years_standard(self):
        assert parse_period_value("10 Years: 21%") == (10, 21.0, None)

    def test_five_years_extra_whitespace(self):
        assert parse_period_value("5 Years:       22%") == (5, 22.0, None)

    def test_five_years_missing_colon(self):
        assert parse_period_value("5 Years          14%") == (5, 14.0, None)

    def test_three_years_trailing_whitespace(self):
        assert parse_period_value("3 Years:     14%             ") == (3, 14.0, None)

    def test_negative_value(self):
        assert parse_period_value("1 Year:         -2%") == (1, -2.0, None)


class TestAliasPeriod:
    def test_ttm(self):
        assert parse_period_value("TTM:            47%") == (1, 47.0, None)

    def test_last_year(self):
        assert parse_period_value("Last Year:    17%") == (1, 17.0, None)

    def test_one_year_alias(self):
        period, value, reason = parse_period_value("1 Year:       27%")
        assert (period, value, reason) == (1, 27.0, None)


class TestFailureCases:
    def test_empty_string(self):
        period, value, reason = parse_period_value("")
        assert period is None and value is None and reason == "EMPTY_VALUE"

    def test_none_value(self):
        period, value, reason = parse_period_value(None)
        assert reason == "EMPTY_VALUE"

    def test_garbage_text(self):
        period, value, reason = parse_period_value("Not Available")
        assert reason == "PARSE_ERROR"

    def test_missing_percent_sign(self):
        period, value, reason = parse_period_value("10 Years: 21")
        assert reason == "PARSE_ERROR"
