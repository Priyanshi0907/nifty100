"""Sprint 5, Day 31/32 — tests for src/analytics/cashflow_intelligence.py."""

import pandas as pd

from cashflow_intelligence import (
    compute_distress_and_deleveraging,
    compute_pattern_changes,
    latest_real_pattern,
)


class TestDistressAndDeleveraging:
    def test_distress_flag_true_when_cfo_negative_cff_positive(self):
        cashflow = pd.DataFrame({
            "company_id": ["X"], "year": ["2024-03"],
            "operating_activity": [-100.0], "financing_activity": [50.0],
        })
        balancesheet = pd.DataFrame({
            "company_id": ["X", "X"], "year": ["2023-03", "2024-03"], "borrowings": [500.0, 600.0],
        })
        out = compute_distress_and_deleveraging(cashflow, balancesheet)
        assert bool(out.loc["X", "distress_flag"]) is True

    def test_distress_flag_false_when_cfo_positive(self):
        cashflow = pd.DataFrame({
            "company_id": ["X"], "year": ["2024-03"],
            "operating_activity": [100.0], "financing_activity": [50.0],
        })
        balancesheet = pd.DataFrame({
            "company_id": ["X", "X"], "year": ["2023-03", "2024-03"], "borrowings": [500.0, 400.0],
        })
        out = compute_distress_and_deleveraging(cashflow, balancesheet)
        assert bool(out.loc["X", "distress_flag"]) is False

    def test_deleveraging_flag_true_when_cff_negative_and_borrowings_declining(self):
        cashflow = pd.DataFrame({
            "company_id": ["X"], "year": ["2024-03"],
            "operating_activity": [100.0], "financing_activity": [-50.0],
        })
        balancesheet = pd.DataFrame({
            "company_id": ["X", "X"], "year": ["2023-03", "2024-03"], "borrowings": [500.0, 400.0],
        })
        out = compute_distress_and_deleveraging(cashflow, balancesheet)
        assert bool(out.loc["X", "deleveraging_flag"]) is True

    def test_deleveraging_flag_false_when_borrowings_rising(self):
        cashflow = pd.DataFrame({
            "company_id": ["X"], "year": ["2024-03"],
            "operating_activity": [100.0], "financing_activity": [-50.0],
        })
        balancesheet = pd.DataFrame({
            "company_id": ["X", "X"], "year": ["2023-03", "2024-03"], "borrowings": [400.0, 500.0],
        })
        out = compute_distress_and_deleveraging(cashflow, balancesheet)
        assert bool(out.loc["X", "deleveraging_flag"]) is False

    def test_single_year_of_balancesheet_history_no_crash(self):
        cashflow = pd.DataFrame({
            "company_id": ["Y"], "year": ["2024-03"],
            "operating_activity": [-10.0], "financing_activity": [20.0],
        })
        balancesheet = pd.DataFrame({"company_id": ["Y"], "year": ["2024-03"], "borrowings": [100.0]})
        out = compute_distress_and_deleveraging(cashflow, balancesheet)
        assert bool(out.loc["Y", "deleveraging_flag"]) is False  # can't tell YoY with 1 year


class TestLatestRealPattern:
    def test_excludes_no_data_rows(self):
        capital_alloc = pd.DataFrame({
            "company_id": ["X", "X"],
            "year": ["2023-03", "2024-09"],
            "pattern_label": ["Reinvestor", "No Data"],
        })
        result = latest_real_pattern(capital_alloc)
        assert result["X"] == "Reinvestor"

    def test_missing_when_only_no_data_available(self):
        capital_alloc = pd.DataFrame({
            "company_id": ["X"], "year": ["2024-09"], "pattern_label": ["No Data"],
        })
        result = latest_real_pattern(capital_alloc)
        assert "X" not in result.index


class TestPatternChanges:
    def test_no_data_periods_excluded_from_change_detection(self):
        capital_alloc = pd.DataFrame({
            "company_id": ["X", "X", "X"],
            "year": ["2022-03", "2023-03", "2024-09"],
            "pattern_label": ["Reinvestor", "Reinvestor", "No Data"],
        })
        changes = compute_pattern_changes(capital_alloc)
        assert len(changes) == 0  # same pattern both real years; No Data year excluded

    def test_real_change_detected(self):
        capital_alloc = pd.DataFrame({
            "company_id": ["X", "X"],
            "year": ["2022-03", "2023-03"],
            "pattern_label": ["Reinvestor", "Distress Signal"],
        })
        changes = compute_pattern_changes(capital_alloc)
        assert len(changes) == 1
        assert changes.iloc[0]["to_pattern"] == "Distress Signal"
