import sqlite3
from pathlib import Path

import clustering
import pandas as pd
import pytest

DB_PATH = Path(__file__).resolve().parents[2] / "data" / "nifty100.db"


@pytest.fixture(scope="module")
def conn():
    con = sqlite3.connect(DB_PATH)
    yield con
    con.close()


@pytest.fixture(scope="module")
def ratios_sectors(conn):
    return clustering.load_inputs(conn)


def test_latest_complete_year_skips_null_placeholder_row():
    """A company whose chronologically-latest row is all-null (e.g. a
    '2024-09' interim placeholder) must resolve to its latest row that
    actually has net_profit_margin_pct populated, not the empty one."""
    ratios = pd.DataFrame(
        [
            {"company_id": "X", "year": "2023-03", "net_profit_margin_pct": 10.0, "return_on_equity_pct": 5.0},
            {"company_id": "X", "year": "2024-03", "net_profit_margin_pct": 12.0, "return_on_equity_pct": 6.0},
            {"company_id": "X", "year": "2024-09", "net_profit_margin_pct": None, "return_on_equity_pct": None},
        ]
    )
    latest = clustering.latest_complete_year(ratios)
    assert len(latest) == 1
    assert latest.iloc[0]["year"] == "2024-03"
    assert latest.iloc[0]["net_profit_margin_pct"] == 12.0


def test_latest_complete_year_real_db_has_no_null_gate_column(ratios_sectors):
    ratios, _ = ratios_sectors
    latest = clustering.latest_complete_year(ratios)
    assert latest["net_profit_margin_pct"].notna().all()


def test_impute_with_sector_median_fills_missing():
    df = pd.DataFrame(
        {
            "broad_sector": ["A", "A", "A", "B", "B"],
            "metric": [10.0, None, 30.0, None, 40.0],
        }
    )
    out = clustering.impute_with_sector_median(df, ["metric"])
    assert out["metric"].isna().sum() == 0
    # Sector A median of [10, 30] = 20.0
    assert out.loc[1, "metric"] == 20.0
    # Sector B has only one non-null value (40.0) -> median is 40.0
    assert out.loc[3, "metric"] == 40.0


def test_impute_falls_back_to_global_median_when_sector_entirely_missing():
    df = pd.DataFrame(
        {
            "broad_sector": ["A", "A", "B"],
            "metric": [10.0, 20.0, None],
        }
    )
    out = clustering.impute_with_sector_median(df, ["metric"])
    # Sector B has no non-null values at all -> falls back to global median (15.0)
    assert out.loc[2, "metric"] == 15.0


def test_build_latest_year_snapshot_covers_all_92_companies(ratios_sectors):
    ratios, sectors = ratios_sectors
    snapshot = clustering.build_latest_year_snapshot(ratios, sectors)
    assert snapshot["company_id"].nunique() == 92
    assert "broad_sector" in snapshot.columns
    assert "fcf_cagr_5yr" in snapshot.columns


def test_run_kmeans_assigns_all_companies_to_5_clusters(ratios_sectors):
    ratios, sectors = ratios_sectors
    snapshot = clustering.build_latest_year_snapshot(ratios, sectors)
    snapshot = clustering.impute_with_sector_median(snapshot, clustering.CLUSTER_FEATURES)
    clustered, _km, _scaler = clustering.run_kmeans(snapshot)
    assert clustered["company_id"].nunique() == 92
    assert clustered["cluster_id"].nunique() == clustering.N_CLUSTERS
    assert (clustered["distance_from_centroid"] >= 0).all()


def test_run_kmeans_is_reproducible_with_fixed_random_state(ratios_sectors):
    ratios, sectors = ratios_sectors
    snapshot = clustering.build_latest_year_snapshot(ratios, sectors)
    snapshot = clustering.impute_with_sector_median(snapshot, clustering.CLUSTER_FEATURES)
    clustered_a, _, _ = clustering.run_kmeans(snapshot)
    clustered_b, _, _ = clustering.run_kmeans(snapshot)
    pd.testing.assert_series_equal(
        clustered_a.set_index("company_id")["cluster_id"],
        clustered_b.set_index("company_id")["cluster_id"],
    )


def test_name_clusters_produces_5_unique_names(ratios_sectors):
    ratios, sectors = ratios_sectors
    snapshot = clustering.build_latest_year_snapshot(ratios, sectors)
    snapshot = clustering.impute_with_sector_median(snapshot, clustering.CLUSTER_FEATURES)
    clustered, _, _ = clustering.run_kmeans(snapshot)
    profile = clustering.profile_clusters(clustered)
    names = clustering.name_clusters(profile)
    assert len(names) == clustering.N_CLUSTERS
    assert len(set(names.values())) == clustering.N_CLUSTERS


def test_detect_outliers_flags_extreme_zscore():
    baseline_vals = [10.0, 11.0, 12.0, 9.0, 10.5, 9.5, 10.2, 9.8, 10.1, 9.9, 10.3, 9.7, 10.4, 9.6]
    ids = [f"C{i}" for i in range(len(baseline_vals))] + ["OUTLIER"]
    vals = [*baseline_vals, 500.0]
    ratios = pd.DataFrame(
        [
            {
                "company_id": c,
                "year": "2024-03",
                "net_profit_margin_pct": v,
                "return_on_equity_pct": 10.0,
                "return_on_capital_employed_pct": 10.0,
                "operating_profit_margin_pct": 10.0,
                "debt_to_equity": 1.0,
                "interest_coverage": 5.0,
                "asset_turnover": 1.0,
                "revenue_cagr_5yr": 10.0,
                "pat_cagr_5yr": 10.0,
                "free_cash_flow_cr": 100.0,
            }
            for c, v in zip(ids, vals, strict=True)
        ]
    )
    sectors = pd.DataFrame({"company_id": ids, "broad_sector": ["S"] * len(ids)})
    outliers = clustering.detect_outliers(ratios, sectors)
    assert "OUTLIER" in outliers["company_id"].values
    assert (outliers.loc[outliers["company_id"] == "OUTLIER", "metric"] == "net_profit_margin_pct").any()


def test_compute_portfolio_stats_has_required_percentile_columns(ratios_sectors):
    ratios, _ = ratios_sectors
    stats = clustering.compute_portfolio_stats(ratios)
    for col in ["metric", "P10", "P25", "P50", "P75", "P90", "Mean", "Std"]:
        assert col in stats.columns
    assert set(stats["metric"]) == set(clustering.CORE_KPIS)
