"""
tests/etl/test_loader.py
==========================
Integration-level tests for the ETL loader: dedup behaviour, schema
alignment, and load_audit completeness. These run against the actual
project data files so they double as a regression check on the full
pipeline (Sprint 1 exit criteria).
"""

import sqlite3
from pathlib import Path

import pandas as pd
import pytest

import loader

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def loaded_tables():
    tables, audit_rows, reject_rows = loader.load_all()
    return tables, audit_rows, reject_rows


class TestLoadAuditCompleteness:

    def test_all_12_files_present_in_audit(self, loaded_tables):
        _, audit_rows, _ = loaded_tables
        names = {r["table"] for r in audit_rows}
        expected = set(loader.CORE_FILES) | set(loader.SUPP_FILES)
        assert names == expected

    def test_companies_row_count_is_92(self, loaded_tables):
        tables, _, _ = loaded_tables
        assert len(tables["companies"]) == 92

    def test_stock_prices_row_count_is_5520(self, loaded_tables):
        tables, _, _ = loaded_tables
        assert len(tables["stock_prices"]) == 5520

    def test_no_negative_rejected_counts(self, loaded_tables):
        _, audit_rows, _ = loaded_tables
        for r in audit_rows:
            assert r["rejected"] >= 0, f"{r['table']} has negative rejected count"

    def test_audit_has_runtime_and_timestamp(self, loaded_tables):
        _, audit_rows, _ = loaded_tables
        for r in audit_rows:
            assert "runtime_s" in r and r["runtime_s"] >= 0
            assert "timestamp" in r and r["timestamp"]


class TestDeduplication:

    def test_profitandloss_no_duplicate_company_year(self, loaded_tables):
        tables, _, _ = loaded_tables
        df = tables["profitandloss"]
        assert not df.duplicated(subset=["company_id", "year"]).any()

    def test_balancesheet_no_duplicate_company_year(self, loaded_tables):
        tables, _, _ = loaded_tables
        df = tables["balancesheet"]
        assert not df.duplicated(subset=["company_id", "year"]).any()

    def test_cashflow_no_duplicate_company_year(self, loaded_tables):
        tables, _, _ = loaded_tables
        df = tables["cashflow"]
        assert not df.duplicated(subset=["company_id", "year"]).any()

    def test_financial_ratios_no_duplicate_company_year(self, loaded_tables):
        tables, _, _ = loaded_tables
        df = tables["financial_ratios"]
        assert not df.duplicated(subset=["company_id", "year"]).any()


class TestFKIntegrityEnforcement:

    def test_no_orphan_company_ids_remain(self, loaded_tables):
        tables, _, _ = loaded_tables
        valid_ids = set(tables["companies"]["id"])
        for name, df in tables.items():
            if name == "companies" or "company_id" not in df.columns:
                continue
            orphans = set(df["company_id"]) - valid_ids
            assert not orphans, f"{name} still has orphan company_ids: {orphans}"


class TestSchemaAlignment:

    def test_documents_columns_renamed(self, loaded_tables):
        tables, _, _ = loaded_tables
        df = tables["documents"]
        assert "year" in df.columns
        assert "annual_report" in df.columns
        assert "Year" not in df.columns
        assert "Annual_Report" not in df.columns

    def test_peer_groups_is_benchmark_is_int(self, loaded_tables):
        tables, _, _ = loaded_tables
        df = tables["peer_groups"]
        assert set(df["is_benchmark"].unique()).issubset({0, 1})


class TestDatabaseIntegrity:

    @classmethod
    @pytest.fixture(scope="class")
    def conn(cls):
        db_path = PROJECT_ROOT / "data" / "nifty100.db"
        assert db_path.exists(), "nifty100.db must be built (run loader.py) before this test"
        c = sqlite3.connect(db_path)
        c.execute("PRAGMA foreign_keys = ON")
        yield c
        c.close()

    def test_foreign_key_check_returns_zero_rows(self, conn):
        violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        assert violations == []

    def test_companies_count_is_92(self, conn):
        count = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
        assert count == 92

    def test_fourteen_tables_exist_post_sprint3(self, conn):
        """
        13 tables as of Sprint 2 (12 Sprint-1 staging tables +
        financial_ratios_raw) + peer_percentiles, added in Sprint 3
        (src/analytics/peer.py) = 14 tables.
        """
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        names = {t[0] for t in tables}
        assert len(tables) == 14
        assert "financial_ratios_raw" in names
        assert "financial_ratios" in names
        assert "peer_percentiles" in names
