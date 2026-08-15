"""
clustering.py
==============
Sprint 6, Day 36-37 — KMeans Clustering + Cluster Profiling.

Assigns all 92 companies to one of 5 archetype clusters based on their
latest-year financial profile, using:
    return_on_equity_pct, debt_to_equity, revenue_cagr_5yr,
    fcf_cagr_5yr, operating_profit_margin_pct

Pipeline:
    1. Build latest-year feature matrix (one row per company).
    2. Impute missing values with the company's broad_sector median
       for that feature (falls back to the global median for any
       feature that is entirely missing within a sector).
    3. StandardScaler to zero mean / unit variance.
    4. KMeans(n_clusters=5, random_state=42) for reproducibility.
    5. Elbow plot (inertia vs k, k=2..10) -> reports/elbow_plot.png.
    6. Profile each cluster (mean/median of the 5 input features) and
       assign a descriptive name based on the profile shape.
    7. Correlation heatmap of 10 core KPIs (latest year) -> reports/correlation_heatmap.png.
    8. Outlier detection: per-broad_sector Z-score > 3 on any of the
       10 KPIs -> output/outlier_report.csv.
    9. Portfolio percentile stats (P10/P25/P50/P75/P90/Mean/Std) for
       the same 10 KPIs -> output/portfolio_stats.csv.

Outputs:
    - output/cluster_labels.csv
    - reports/elbow_plot.png
    - reports/correlation_heatmap.png
    - output/outlier_report.csv
    - output/portfolio_stats.csv
"""

from __future__ import annotations

import logging
import sqlite3
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cashflow_intelligence import compute_fcf_cagr_5yr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "screener"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("analytics.clustering")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
REPORTS_DIR = PROJECT_ROOT / "reports"

CLUSTER_FEATURES = [
    "return_on_equity_pct",
    "debt_to_equity",
    "revenue_cagr_5yr",
    "fcf_cagr_5yr",
    "operating_profit_margin_pct",
]

# The 10 core KPIs used for the correlation heatmap, outlier report,
# and portfolio_stats.csv (broader than the 5 clustering features so
# the correlation/percentile deliverables are informative on their own).
CORE_KPIS = [
    "return_on_equity_pct",
    "return_on_capital_employed_pct",
    "net_profit_margin_pct",
    "operating_profit_margin_pct",
    "debt_to_equity",
    "interest_coverage",
    "asset_turnover",
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
    "fcf_cagr_5yr",
]

RANDOM_STATE = 42
N_CLUSTERS = 5


def latest_complete_year(ratios: pd.DataFrame, gate_col: str = "net_profit_margin_pct") -> pd.DataFrame:
    """Latest financial_ratios row per company, gated on `gate_col`
    being non-null. Reuses the pattern established in
    src/screener/snapshot.py: the raw per-company latest row can land
    on a near-empty interim/placeholder period (e.g. many companies
    carry a '2024-09' row where almost every KPI including
    net_profit_margin_pct is null), which would otherwise silently
    poison any "latest year" computation with all-NaN rows. Gating on
    net_profit_margin_pct (available from P&L data for all 92
    companies) skips those placeholder rows without excluding
    companies like SBIN whose balance-sheet-derived fields (ROE, D/E)
    are legitimately unavailable."""
    complete = ratios.dropna(subset=[gate_col])
    return complete.sort_values("year").groupby("company_id", as_index=False).tail(1)


def load_inputs(conn: sqlite3.Connection) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load inputs."""
    ratios = pd.read_sql("SELECT * FROM financial_ratios", conn)
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    return ratios, sectors


def build_latest_year_snapshot(ratios: pd.DataFrame, sectors: pd.DataFrame) -> pd.DataFrame:
    """One row per company: latest COMPLETE year's KPI values (see
    latest_complete_year), plus fcf_cagr_5yr (computed separately
    since it isn't a stored column) and broad_sector for sector-median
    imputation / outlier grouping."""
    latest = latest_complete_year(ratios).set_index("company_id")
    fcf_cagr = compute_fcf_cagr_5yr(ratios)
    latest = latest.join(fcf_cagr, how="left")
    latest = latest.join(sectors.set_index("company_id")["broad_sector"], how="left")
    return latest.reset_index().rename(columns={"index": "company_id"})


def impute_with_sector_median(df: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """Impute missing feature values with the company's broad_sector
    median for that feature; falls back to the global median if the
    whole sector is missing that feature."""
    out = df.copy()
    for col in features:
        global_median = out[col].median()
        sector_median = out.groupby("broad_sector")[col].transform("median")
        out[col] = out[col].fillna(sector_median)
        out[col] = out[col].fillna(global_median)
    return out


def run_kmeans(snapshot: pd.DataFrame) -> tuple[pd.DataFrame, KMeans, StandardScaler]:
    """Run kmeans."""
    X = snapshot[CLUSTER_FEATURES].to_numpy()
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    km = KMeans(n_clusters=N_CLUSTERS, random_state=RANDOM_STATE, n_init=10)
    cluster_id = km.fit_predict(X_scaled)

    centroids = km.cluster_centers_
    distances = [float(((X_scaled[i] - centroids[cluster_id[i]]) ** 2).sum() ** 0.5) for i in range(len(X_scaled))]

    result = snapshot[["company_id", "broad_sector", *CLUSTER_FEATURES]].copy()
    result["cluster_id"] = cluster_id
    result["distance_from_centroid"] = distances
    return result, km, scaler


def generate_elbow_plot(snapshot: pd.DataFrame) -> None:
    """Generate elbow plot."""
    X = snapshot[CLUSTER_FEATURES].to_numpy()
    X_scaled = StandardScaler().fit_transform(X)

    inertias = []
    ks = list(range(2, 11))
    for k in ks:
        km = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=10)
        km.fit(X_scaled)
        inertias.append(km.inertia_)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(ks, inertias, marker="o", color="#6366f1")
    ax.axvline(x=N_CLUSTERS, color="#f43f5e", linestyle="--", label=f"k={N_CLUSTERS} (chosen)")
    ax.set_xlabel("Number of clusters (k)")
    ax.set_ylabel("Inertia (within-cluster sum of squares)")
    ax.set_title("KMeans Elbow Plot — Nifty 100 Company Clustering")
    ax.legend()
    fig.tight_layout()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(REPORTS_DIR / "elbow_plot.png", dpi=150)
    plt.close(fig)
    logger.info("Elbow plot saved -> reports/elbow_plot.png (k=2..10 tested, k=%d chosen)", N_CLUSTERS)


def profile_clusters(clustered: pd.DataFrame) -> pd.DataFrame:
    """Profile clusters."""
    return clustered.groupby("cluster_id")[CLUSTER_FEATURES].agg(["mean", "median"])


def name_clusters(profile: pd.DataFrame) -> dict[int, str]:
    """Assigns a descriptive archetype name to each cluster based on
    its mean feature profile (ROE, D/E, growth, FCF growth, margin).
    Ranked heuristically rather than hard thresholds, since cluster
    centroids are relative to this specific 92-company universe."""
    means = profile.xs("mean", axis=1, level=1)
    roe = means["return_on_equity_pct"]
    de = means["debt_to_equity"]
    rev_cagr = means["revenue_cagr_5yr"]
    fcf_cagr = means["fcf_cagr_5yr"]
    opm = means["operating_profit_margin_pct"]

    # Composite scores used only to rank clusters relative to each other.
    quality_score = roe.rank() + opm.rank() - de.rank()
    growth_score = rev_cagr.rank() + fcf_cagr.rank()
    leverage_score = de.rank()

    names: dict[int, str] = {}
    remaining = list(means.index)

    # High-Quality Compounders: best combined quality + reasonable growth.
    best_quality = quality_score.loc[remaining].idxmax()
    names[best_quality] = "High-Quality Compounders"
    remaining.remove(best_quality)

    # Emerging Growth: highest growth score among what's left.
    best_growth = growth_score.loc[remaining].idxmax()
    names[best_growth] = "Emerging Growth"
    remaining.remove(best_growth)

    # Distressed or Turnaround: worst quality score (low ROE/OPM, high D/E) among what's left.
    worst_quality = quality_score.loc[remaining].idxmin()
    names[worst_quality] = "Distressed or Turnaround"
    remaining.remove(worst_quality)

    # Value Cyclicals: highest leverage among what's left.
    most_levered = leverage_score.loc[remaining].idxmax()
    names[most_levered] = "Value Cyclicals"
    remaining.remove(most_levered)

    # Whatever's left is the 5th archetype.
    names[remaining[0]] = "Defensive Dividend Payers"

    return names


def generate_correlation_heatmap(ratios: pd.DataFrame) -> None:
    """Generate correlation heatmap."""
    latest = latest_complete_year(ratios)
    fcf_cagr = compute_fcf_cagr_5yr(ratios)
    latest = latest.set_index("company_id").join(fcf_cagr, how="left")

    corr = latest[CORE_KPIS].corr(method="pearson")

    fig, ax = plt.subplots(figsize=(10, 8))
    sns.heatmap(
        corr, annot=True, fmt=".2f", cmap="coolwarm", center=0, ax=ax, square=True, cbar_kws={"shrink": 0.8}
    )
    ax.set_title("Pearson Correlation — Core KPIs (Latest Year, 92 Companies)")
    fig.tight_layout()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(REPORTS_DIR / "correlation_heatmap.png", dpi=150)
    plt.close(fig)
    logger.info("Correlation heatmap saved -> reports/correlation_heatmap.png")


def detect_outliers(ratios: pd.DataFrame, sectors: pd.DataFrame) -> pd.DataFrame:
    """Z-score per broad_sector for each of the 10 core KPIs (latest
    year); flags any company-metric pair with |Z| > 3."""
    latest = latest_complete_year(ratios)
    fcf_cagr = compute_fcf_cagr_5yr(ratios)
    latest = latest.set_index("company_id").join(fcf_cagr, how="left")
    latest = latest.join(sectors.set_index("company_id")["broad_sector"], how="left").reset_index()
    latest = latest.rename(columns={"index": "company_id"})

    rows = []
    for sector, g in latest.groupby("broad_sector"):
        for metric in CORE_KPIS:
            vals = g[metric]
            std = vals.std(ddof=0)
            mean = vals.mean()
            if std == 0 or pd.isna(std):
                continue
            z = (vals - mean) / std
            flagged = g.loc[z.abs() > 3, "company_id"]
            for cid in flagged:
                rows.append(
                    {
                        "company_id": cid,
                        "broad_sector": sector,
                        "metric": metric,
                        "value": float(g.loc[g["company_id"] == cid, metric].iloc[0]),
                        "sector_mean": float(mean),
                        "sector_std": float(std),
                        "z_score": float(z.loc[g["company_id"] == cid].iloc[0]),
                    }
                )
    return pd.DataFrame(
        rows, columns=["company_id", "broad_sector", "metric", "value", "sector_mean", "sector_std", "z_score"]
    )


def compute_portfolio_stats(ratios: pd.DataFrame) -> pd.DataFrame:
    """Compute portfolio stats."""
    latest = latest_complete_year(ratios)
    fcf_cagr = compute_fcf_cagr_5yr(ratios)
    latest = latest.set_index("company_id").join(fcf_cagr, how="left")

    rows = []
    for metric in CORE_KPIS:
        vals = latest[metric].dropna()
        rows.append(
            {
                "metric": metric,
                "P10": vals.quantile(0.10),
                "P25": vals.quantile(0.25),
                "P50": vals.quantile(0.50),
                "P75": vals.quantile(0.75),
                "P90": vals.quantile(0.90),
                "Mean": vals.mean(),
                "Std": vals.std(ddof=0),
            }
        )
    return pd.DataFrame(rows)


def write_outputs(
    clustered: pd.DataFrame, cluster_names: dict[int, str], outliers: pd.DataFrame, stats: pd.DataFrame
) -> None:
    """Write outputs."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    labels = clustered[["company_id", "cluster_id", "distance_from_centroid"]].copy()
    labels["cluster_name"] = labels["cluster_id"].map(cluster_names)
    labels = labels[["company_id", "cluster_id", "cluster_name", "distance_from_centroid"]]
    labels.to_csv(OUTPUT_DIR / "cluster_labels.csv", index=False)
    logger.info(
        "Wrote output/cluster_labels.csv (%d companies, %d clusters)", len(labels), labels["cluster_id"].nunique()
    )

    outliers.to_csv(OUTPUT_DIR / "outlier_report.csv", index=False)
    logger.info("Wrote output/outlier_report.csv (%d flagged company-metric pairs)", len(outliers))

    stats.to_csv(OUTPUT_DIR / "portfolio_stats.csv", index=False)
    logger.info("Wrote output/portfolio_stats.csv (%d metrics)", len(stats))


def main() -> None:
    """Main."""
    conn = sqlite3.connect(DB_PATH)
    try:
        ratios, sectors = load_inputs(conn)
        snapshot = build_latest_year_snapshot(ratios, sectors)
        snapshot = impute_with_sector_median(snapshot, CLUSTER_FEATURES)

        clustered, _km, _scaler = run_kmeans(snapshot)
        generate_elbow_plot(snapshot)

        profile = profile_clusters(clustered)
        cluster_names = name_clusters(profile)
        logger.info("Cluster archetypes: %s", cluster_names)

        generate_correlation_heatmap(ratios)
        outliers = detect_outliers(ratios, sectors)
        stats = compute_portfolio_stats(ratios)

        write_outputs(clustered, cluster_names, outliers, stats)

        assert clustered["company_id"].nunique() == 92, "Expected all 92 companies to receive a cluster assignment"
        logger.info("Sprint 6, Day 36-37 clustering complete.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
