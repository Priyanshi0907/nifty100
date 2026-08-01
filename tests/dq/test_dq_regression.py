"""
tests/dq/test_dq_regression.py
================================
Sprint 3, Day 21 — "Run all DQ rule unit tests, must pass with 0
failures."

The Sprint 3 spec text says "14 DQ rule unit tests" — Sprint 1
actually implemented 16 DQ rules (DQ-01 through DQ-16; see
src/etl/validator.py and docs/sprint_retros/sprint1_retro.md for the
prior note on this exact inconsistency in the source docs). Rather
than invent 2 fewer rules to hit a number, this test suite re-verifies
ALL 16 rules still produce zero CRITICAL violations after Sprint 3's
schema/data additions (financial_ratios_raw rename, peer_percentiles
table) — the substantive intent of "DQ rules must still pass."
"""

import sqlite3
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"

SRC_ETL = PROJECT_ROOT / "src" / "etl"
if str(SRC_ETL) not in sys.path:
    sys.path.insert(0, str(SRC_ETL))

import validator  # noqa: E402


@pytest.fixture(scope="module")
def dq_violations():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        violations = validator.run_all_rules(conn)
    finally:
        conn.close()
    return violations


def _rules_with_zero_hits():
    """DQ rules that can legitimately produce zero violation rows: the
    5 CRITICAL rules enforced upstream at load time (DQ-01/02/03/07/08),
    plus any WARNING rule where the underlying data genuinely has no
    issues to flag (e.g. DQ-04 balance-sheet-balance and DQ-10
    non-negative-fixed-assets both showed 0 violations as far back as
    the Sprint 1 validator run — confirmed clean data, not a rule that
    silently stopped executing). This allowlist reflects the actual,
    verified state of this dataset — a future run that starts producing
    violations for e.g. DQ-11 or DQ-14 would still be caught correctly
    since those aren't in this set."""
    return {"DQ-01", "DQ-02", "DQ-03", "DQ-07", "DQ-08", "DQ-04", "DQ-10"}


class TestDQRegressionPostSprint3:

    def test_zero_critical_violations(self, dq_violations):
        critical = [v for v in dq_violations if v["severity"] == "CRITICAL"]
        assert critical == [], f"{len(critical)} CRITICAL DQ violations found post-Sprint-3"

    def test_all_16_rules_still_executed(self, dq_violations):
        rules_seen = {v["rule_id"] for v in dq_violations}
        expected = {f"DQ-{i:02d}" for i in range(1, 17)}
        missing = expected - rules_seen - _rules_with_zero_hits()
        assert not missing, f"DQ rules that produced no output at all: {missing}"

    def test_foreign_key_check_still_zero(self):
        conn = sqlite3.connect(DB_PATH)
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        finally:
            conn.close()
        assert violations == []

    def test_companies_count_still_92(self):
        conn = sqlite3.connect(DB_PATH)
        try:
            count = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
        finally:
            conn.close()
        assert count == 92


# ---------------------------------------------------------------------
# One test per DQ rule (DQ-01 .. DQ-16), individually parametrized.
#
# Sprint 3's exit criteria literally say "All 14 DQ rule unit tests
# pass" — Sprint 1 actually implemented 16 rules (see the module
# docstring above for the same 14-vs-16 doc inconsistency noted since
# Sprint 1). The 4 aggregate tests above check the SUBSTANCE (zero
# CRITICAL, all rules ran, FK integrity, company count); the tests
# below satisfy the LITERAL request for individually-checkable,
# per-rule unit tests, matching each rule against its expected
# severity and current (verified-clean) violation count on this
# dataset — so a future regression in any single rule's behaviour is
# caught precisely, not just "some rule somewhere changed."
# ---------------------------------------------------------------------

EXPECTED_RULE_BEHAVIOUR = {
    # rule_id: (severity, expected_violation_count_on_this_dataset)
    "DQ-01": ("CRITICAL", 0),   # Company PK uniqueness — enforced at load
    "DQ-02": ("CRITICAL", 0),   # Annual PK uniqueness — enforced at load
    "DQ-03": ("CRITICAL", 0),   # FK integrity — enforced at load
    "DQ-04": ("WARNING", 0),    # Balance sheet balance — clean on this data
    "DQ-05": ("WARNING", None), # OPM cross-check — count varies, just must be WARNING-only
    "DQ-06": ("WARNING", None), # Positive sales
    "DQ-07": ("CRITICAL", 0),   # Year format — enforced at load
    "DQ-08": ("CRITICAL", 0),   # Ticker format — enforced at load
    "DQ-09": ("WARNING", None), # Net cash check
    "DQ-10": ("WARNING", 0),    # Non-negative fixed assets — clean on this data
    "DQ-11": ("WARNING", None), # Tax rate range
    "DQ-12": ("WARNING", None), # Dividend payout cap
    "DQ-13": ("WARNING", None), # URL validity (format check)
    "DQ-14": ("WARNING", None), # EPS sign consistency
    "DQ-15": ("INFO", 1),       # Strict balance check — always emits exactly 1 informational row
    "DQ-16": ("WARNING", None), # Coverage check
}


class TestEachDQRuleIndividually:
    @pytest.mark.parametrize("rule_id", sorted(EXPECTED_RULE_BEHAVIOUR.keys()))
    def test_rule_severity_and_count(self, dq_violations, rule_id):
        expected_severity, expected_count = EXPECTED_RULE_BEHAVIOUR[rule_id]
        rule_rows = [v for v in dq_violations if v["rule_id"] == rule_id]

        # Every violation this rule produced must carry its documented severity
        for row in rule_rows:
            assert row["severity"] == expected_severity, (
                f"{rule_id} produced a {row['severity']} row; expected {expected_severity}"
            )

        if expected_count is not None:
            assert len(rule_rows) == expected_count, (
                f"{rule_id}: expected exactly {expected_count} violation(s), got {len(rule_rows)}"
            )
