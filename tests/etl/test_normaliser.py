"""
tests/etl/test_normaliser.py
=============================
Unit tests for normalize_year() and normalize_ticker().
20 test cases for normalize_year, 15 for normalize_ticker (35 total),
matching the Sprint 1 Day 02 deliverable requirement (35+ unit tests).
"""

import pytest
from normaliser import normalize_ticker, normalize_year


# ---------------------------------------------------------------------
# normalize_year() — 20 cases
# ---------------------------------------------------------------------

class TestNormalizeYear:

    def test_mar_23_hyphen(self):
        assert normalize_year("Mar-23") == ("2023-03", None)

    def test_mar_2023_space(self):
        assert normalize_year("Mar 2023") == ("2023-03", None)

    def test_march_full_month_name(self):
        assert normalize_year("March 2023") == ("2023-03", None)

    def test_bare_four_digit_year(self):
        assert normalize_year("2023") == ("2023-03", None)

    def test_fy_prefix_two_digit(self):
        assert normalize_year("FY23") == ("2023-03", None)

    def test_fy_prefix_four_digit(self):
        assert normalize_year("FY2023") == ("2023-03", None)

    def test_dec_year_end_company(self):
        assert normalize_year("Dec-22") == ("2022-12", None)

    def test_dec_2022_space_form(self):
        assert normalize_year("Dec 2022") == ("2022-12", None)

    def test_jun_year_end_bank(self):
        assert normalize_year("Jun-23") == ("2023-06", None)

    def test_already_normalised_passthrough(self):
        assert normalize_year("2023-03") == ("2023-03", None)

    def test_sep_2011_interim(self):
        assert normalize_year("Sep 2011") == ("2011-09", None)

    def test_garbage_string_rejected(self):
        value, err = normalize_year("xyz")
        assert value is None and err == "PARSE_ERROR"

    def test_ttm_rejected(self):
        value, err = normalize_year("TTM")
        assert value is None and err == "PARSE_ERROR"

    def test_interim_9m_label_rejected(self):
        value, err = normalize_year("Mar 2016 9m")
        assert value is None and err == "PARSE_ERROR"

    def test_typo_extra_token_rejected(self):
        value, err = normalize_year("Mar 2023 15")
        assert value is None and err == "PARSE_ERROR"

    def test_float_year_rejected(self):
        value, err = normalize_year("2024.5")
        assert value is None and err == "PARSE_ERROR"

    def test_none_value_rejected(self):
        value, err = normalize_year(None)
        assert value is None and err == "NULL_VALUE"

    def test_nan_string_rejected(self):
        value, err = normalize_year("nan")
        assert value is None and err == "NULL_VALUE"

    def test_empty_string_rejected(self):
        value, err = normalize_year("")
        assert value is None and err == "NULL_VALUE"

    def test_out_of_range_year_rejected(self):
        value, err = normalize_year("1899")
        assert value is None and err == "OUT_OF_RANGE"

    def test_unknown_month_rejected(self):
        value, err = normalize_year("Xyz 2023")
        assert value is None and err == "UNKNOWN_MONTH"

    def test_whitespace_stripped(self):
        assert normalize_year("  Mar-23  ") == ("2023-03", None)


# ---------------------------------------------------------------------
# normalize_ticker() — 15 cases
# ---------------------------------------------------------------------

class TestNormalizeTicker:

    def test_already_upper(self):
        assert normalize_ticker("TCS") == ("TCS", None)

    def test_lowercase_converted(self):
        assert normalize_ticker("tcs") == ("TCS", None)

    def test_mixed_case_converted(self):
        assert normalize_ticker("Tcs") == ("TCS", None)

    def test_whitespace_stripped_both_sides(self):
        assert normalize_ticker("  TCS  ") == ("TCS", None)

    def test_hyphenated_ticker_preserved(self):
        assert normalize_ticker("BAJAJ-AUTO") == ("BAJAJ-AUTO", None)

    def test_ampersand_ticker_preserved(self):
        assert normalize_ticker("M&M") == ("M&M", None)

    def test_lowercase_hyphenated_normalised(self):
        assert normalize_ticker("bajaj-auto") == ("BAJAJ-AUTO", None)

    def test_none_rejected(self):
        value, err = normalize_ticker(None)
        assert value is None and err == "NULL_VALUE"

    def test_empty_string_rejected(self):
        value, err = normalize_ticker("")
        assert value is None and err == "NULL_VALUE"

    def test_missing_literal_rejected(self):
        value, err = normalize_ticker("MISSING")
        assert value is None and err == "NULL_VALUE"

    def test_too_short_rejected(self):
        value, err = normalize_ticker("A")
        assert value is None and err == "BAD_LENGTH"

    def test_too_long_rejected(self):
        value, err = normalize_ticker("A" * 13)
        assert value is None and err == "BAD_LENGTH"

    def test_min_length_boundary_ok(self):
        assert normalize_ticker("AB") == ("AB", None)

    def test_max_length_boundary_ok(self):
        assert normalize_ticker("A" * 12) == ("A" * 12, None)

    def test_numeric_string_ticker(self):
        # Not typical for NSE but should still normalise, not crash
        assert normalize_ticker("123") == ("123", None)
