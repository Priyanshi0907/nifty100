"""
populate_financial_ratios.py
==============================
Module 2 — Ratio Engine main pipeline (Sprint 2, Day 12).

Runs every function in ratios.py, cagr.py, and cashflow_kpis.py over
the full 92-company universe and writes the results to a NEW
`financial_ratios` table in nifty100.db.

Table renaming: Sprint 1 loaded a supplementary, pre-computed
financial_ratios.xlsx into a `financial_ratios` staging table. That
table is renamed to `financial_ratios_raw` here (preserved, not
dropped) so it remains available for the Day 13 cross-validation step,
and the name `financial_ratios` is reserved for this sprint's
validated, engine-computed analytical table — which is what every
downstream module (screener, health score, dashboard) should query.

Usage
-----
    python src/analytics/populate_financial_ratios.py
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from cagr import cagr_for_windows
from cashflow_kpis import (
    capex_intensity,
    capex_intensity_label,
    cfo_quality_label,
    cfo_quality_score,
    classify_capital_allocation,
    fcf_conversion_rate,
    free_cash_flow,
)
from ratios import (
    apply_sector_relative_roce_band,
    asset_turnover,
    debt_to_equity,
    ebit,
    high_leverage_flag,
    icr_label,
    icr_risk_flag,
    interest_coverage_ratio,
    net_debt,
    net_profit_margin,
    opm_cross_check,
    operating_profit_margin,
    return_on_assets,
    return_on_capital_employed,
    return_on_equity,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("analytics.ratio_engine")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FINANCIAL_RATIOS_SCHEMA = """
CREATE TABLE financial_ratios (
    id                              INTEGER PRIMARY KEY,
    company_id                      TEXT NOT NULL,
    year                            TEXT NOT NULL,

    net_profit_margin_pct           REAL,
    operating_profit_margin_pct     REAL,
    opm_cross_check_diff            REAL,
    return_on_equity_pct            REAL,
    return_on_capital_employed_pct  REAL,
    roce_band                       TEXT,
    return_on_assets_pct            REAL,

    debt_to_equity                  REAL,
    high_leverage_flag              INTEGER,
    interest_coverage               REAL,
    icr_label                       TEXT,
    icr_risk_flag                   INTEGER,
    net_debt_cr                     REAL,
    asset_turnover                  REAL,

    free_cash_flow_cr               REAL,
    capex_cr                        REAL,
    capex_intensity_pct             REAL,
    capex_intensity_label           TEXT,
    fcf_conversion_pct              REAL,
    cfo_quality_score               REAL,
    cfo_quality_label               TEXT,

    earnings_per_share              REAL,
    book_value_per_share            REAL,
    dividend_payout_ratio_pct       REAL,
    total_debt_cr                   REAL,
    cash_from_operations_cr         REAL,

    revenue_cagr_3yr REAL, revenue_cagr_3yr_flag TEXT,
    revenue_cagr_5yr REAL, revenue_cagr_5yr_flag TEXT,
    revenue_cagr_10yr REAL, revenue_cagr_10yr_flag TEXT,
    pat_cagr_3yr REAL, pat_cagr_3yr_flag TEXT,
    pat_cagr_5yr REAL, pat_cagr_5yr_flag TEXT,
    pat_cagr_10yr REAL, pat_cagr_10yr_flag TEXT,
    eps_cagr_3yr REAL, eps_cagr_3yr_flag TEXT,
    eps_cagr_5yr REAL, eps_cagr_5yr_flag TEXT,
    eps_cagr_10yr REAL, eps_cagr_10yr_flag TEXT,

    composite_quality_score         REAL,

    UNIQUE (company_id, year),
    FOREIGN KEY (company_id) REFERENCES companies(id)
);
"""


def load_source_tables(conn: sqlite3.Connection):
    """Load source tables."""
    companies = pd.read_sql("SELECT * FROM companies", conn)
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    pl = pd.read_sql("SELECT * FROM profitandloss", conn)
    bs = pd.read_sql("SELECT * FROM balancesheet", conn)
    cf = pd.read_sql("SELECT * FROM cashflow", conn)
    companies = companies.merge(sectors, left_on="id", right_on="company_id", how="left", suffixes=("", "_sec"))
    return companies, pl, bs, cf


def build_universe(pl: pd.DataFrame, bs: pd.DataFrame, cf: pd.DataFrame) -> pd.DataFrame:
    """Outer-join P&L, BS, CF on (company_id, year) so every company-year
    that appears in ANY of the three statements gets a row (missing
    fields become NaN, which every ratio function treats as None-safe)."""
    universe = pd.merge(
        pl, bs, on=["company_id", "year"], how="outer", suffixes=("_pl", "_bs")
    )
    universe = pd.merge(
        universe, cf, on=["company_id", "year"], how="outer", suffixes=("", "_cf")
    )
    return universe.sort_values(["company_id", "year"]).reset_index(drop=True)


def _nz(x):
    """None-safe: NaN -> None, else passthrough."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return None
    return x


def compute_row_level_ratios(universe: pd.DataFrame, companies: pd.DataFrame) -> pd.DataFrame:
    """Compute row level ratios."""
    fin_sector_ids = set(companies.loc[companies["broad_sector"] == "Financials", "id"])

    records = []
    for _, r in universe.iterrows():
        sales = _nz(r.get("sales"))
        net_profit = _nz(r.get("net_profit"))
        operating_profit = _nz(r.get("operating_profit"))
        other_income = _nz(r.get("other_income"))
        interest = _nz(r.get("interest"))
        depreciation = _nz(r.get("depreciation"))
        opm_pct_reported = _nz(r.get("opm_percentage"))
        eps = _nz(r.get("eps"))
        dividend_payout = _nz(r.get("dividend_payout"))

        equity_capital = _nz(r.get("equity_capital"))
        reserves = _nz(r.get("reserves"))
        borrowings = _nz(r.get("borrowings"))
        total_assets = _nz(r.get("total_assets"))
        investments = _nz(r.get("investments"))

        cfo = _nz(r.get("operating_activity"))
        cfi = _nz(r.get("investing_activity"))
        cff = _nz(r.get("financing_activity"))

        is_financials = r["company_id"] in fin_sector_ids

        npm = net_profit_margin(net_profit, sales) if net_profit is not None else None
        opm = operating_profit_margin(operating_profit, sales) if operating_profit is not None else None
        opm_diff = opm_cross_check(opm, opm_pct_reported)
        roe = return_on_equity(net_profit, equity_capital, reserves) if net_profit is not None else None
        ebit_val = ebit(operating_profit, depreciation) if operating_profit is not None else None
        roce = return_on_capital_employed(ebit_val, equity_capital, reserves, borrowings) if ebit_val is not None else None
        roa = return_on_assets(net_profit, total_assets) if net_profit is not None else None

        de = debt_to_equity(borrowings, equity_capital, reserves) if borrowings is not None else None
        hl_flag = high_leverage_flag(de, is_financials)
        icr = interest_coverage_ratio(operating_profit, other_income, interest) if operating_profit is not None else None
        icr_lbl = icr_label(icr, interest)
        icr_risk = icr_risk_flag(icr)
        ndebt = net_debt(borrowings, investments) if borrowings is not None else None
        at_ratio = asset_turnover(sales, total_assets) if sales is not None else None

        fcf = free_cash_flow(cfo, cfi) if (cfo is not None or cfi is not None) else None
        capex_val = abs(cfi) if cfi is not None else None
        capex_int = capex_intensity(cfi, sales) if (cfi is not None and sales is not None) else None
        capex_lbl = capex_intensity_label(capex_int)
        fcf_conv = fcf_conversion_rate(fcf, operating_profit) if (fcf is not None and operating_profit is not None) else None

        records.append({
            "company_id": r["company_id"], "year": r["year"],
            "net_profit_margin_pct": npm,
            "operating_profit_margin_pct": opm,
            "opm_cross_check_diff": opm_diff,
            "return_on_equity_pct": roe,
            "return_on_capital_employed_pct": roce,
            "return_on_assets_pct": roa,
            "debt_to_equity": de,
            "high_leverage_flag": int(hl_flag),
            "interest_coverage": icr,
            "icr_label": icr_lbl,
            "icr_risk_flag": int(icr_risk),
            "net_debt_cr": ndebt,
            "asset_turnover": at_ratio,
            "free_cash_flow_cr": fcf,
            "capex_cr": capex_val,
            "capex_intensity_pct": capex_int,
            "capex_intensity_label": capex_lbl,
            "fcf_conversion_pct": fcf_conv,
            "earnings_per_share": eps,
            "dividend_payout_ratio_pct": dividend_payout,
            "total_debt_cr": borrowings,
            "cash_from_operations_cr": cfo,
            "cfo": cfo, "cff": cff, "cfi": cfi,  # kept for capital allocation step
            "net_profit": net_profit, "equity_capital": equity_capital, "reserves": reserves,
            "is_financials": is_financials,
        })

    df = pd.DataFrame(records)

    # Book value per share needs face_value + equity from companies table
    fv_map = companies.set_index("id")["face_value"].to_dict()
    df["face_value"] = df["company_id"].map(fv_map)
    df["book_value_per_share"] = df.apply(
        lambda r: ((r["equity_capital"] or 0) + (r["reserves"] or 0)) / (r["equity_capital"] / r["face_value"])
        if r["equity_capital"] not in (None, 0) and r["face_value"] not in (None, 0)
        else None,
        axis=1,
    )

    # Sector-relative ROCE band
    sector_map = companies.set_index("id")["broad_sector"].to_dict()
    df["broad_sector"] = df["company_id"].map(sector_map)
    fin_median_roce = df.loc[
        (df["broad_sector"] == "Financials") & (df["return_on_capital_employed_pct"].notna()),
        "return_on_capital_employed_pct",
    ].median()
    df["roce_band"] = df.apply(
        lambda r: apply_sector_relative_roce_band(
            r["return_on_capital_employed_pct"], r["is_financials"],
            sector_median_roce=fin_median_roce if r["is_financials"] else None,
        ),
        axis=1,
    )

    return df


def compute_cfo_quality(df: pd.DataFrame) -> pd.DataFrame:
    """5-year trailing CFO/PAT average per company-year."""
    df = df.sort_values(["company_id", "year"]).reset_index(drop=True)
    scores, labels = [], []
    for idx, row in df.iterrows():
        company = row["company_id"]
        year = row["year"]
        hist = df[(df["company_id"] == company) & (df["year"] <= year)].tail(5)
        score = cfo_quality_score(hist["cfo"].tolist(), hist["net_profit"].tolist())
        scores.append(score)
        labels.append(cfo_quality_label(score))
    df["cfo_quality_score"] = scores
    df["cfo_quality_label"] = labels
    return df


def compute_capital_allocation(df: pd.DataFrame) -> pd.DataFrame:
    """Compute capital allocation."""
    signs = df.apply(
        lambda r: classify_capital_allocation(r["cfo"], r["cfi"], r["cff"], r["dividend_payout_ratio_pct"]),
        axis=1,
    )
    df["cfo_sign"] = signs.apply(lambda t: t[0])
    df["cfi_sign"] = signs.apply(lambda t: t[1])
    df["cff_sign"] = signs.apply(lambda t: t[2])
    df["capital_allocation_pattern"] = signs.apply(lambda t: t[3])
    return df


def compute_cagrs(df: pd.DataFrame, pl: pd.DataFrame) -> pd.DataFrame:
    """CAGR for revenue, PAT, EPS at 3/5/10yr windows, per company."""
    out_rows = []
    for company_id, grp in pl.sort_values("year").groupby("company_id"):
        rev_pairs = list(zip(grp["year"], grp["sales"]))
        pat_pairs = list(zip(grp["year"], grp["net_profit"]))
        eps_pairs = list(zip(grp["year"], grp["eps"]))

        rev_cagr = cagr_for_windows(rev_pairs, windows=(3, 5, 10))
        pat_cagr = cagr_for_windows(pat_pairs, windows=(3, 5, 10))
        eps_cagr = cagr_for_windows(eps_pairs, windows=(3, 5, 10))

        latest_year = grp["year"].max()
        out_rows.append({
            "company_id": company_id, "year": latest_year,
            "revenue_cagr_3yr": rev_cagr[3][0], "revenue_cagr_3yr_flag": rev_cagr[3][1],
            "revenue_cagr_5yr": rev_cagr[5][0], "revenue_cagr_5yr_flag": rev_cagr[5][1],
            "revenue_cagr_10yr": rev_cagr[10][0], "revenue_cagr_10yr_flag": rev_cagr[10][1],
            "pat_cagr_3yr": pat_cagr[3][0], "pat_cagr_3yr_flag": pat_cagr[3][1],
            "pat_cagr_5yr": pat_cagr[5][0], "pat_cagr_5yr_flag": pat_cagr[5][1],
            "pat_cagr_10yr": pat_cagr[10][0], "pat_cagr_10yr_flag": pat_cagr[10][1],
            "eps_cagr_3yr": eps_cagr[3][0], "eps_cagr_3yr_flag": eps_cagr[3][1],
            "eps_cagr_5yr": eps_cagr[5][0], "eps_cagr_5yr_flag": eps_cagr[5][1],
            "eps_cagr_10yr": eps_cagr[10][0], "eps_cagr_10yr_flag": eps_cagr[10][1],
        })
    cagr_df = pd.DataFrame(out_rows)
    # CAGR is a per-company (not per-year) metric in this design — computed
    # once as of the latest available year and merged onto that row only.
    return df.merge(cagr_df, on=["company_id", "year"], how="left")


def _winsorized_scale(series: pd.Series, p_low=10, p_high=90) -> pd.Series:
    """Scale a metric to 0-100 using P10/P90 winsorisation (per Section 13)."""
    valid = series.dropna()
    if valid.empty:
        return pd.Series([None] * len(series), index=series.index)
    lo, hi = np.percentile(valid, [p_low, p_high])
    if hi == lo:
        return pd.Series([50.0 if pd.notna(v) else None for v in series], index=series.index)
    clipped = series.clip(lower=lo, upper=hi)
    scaled = (clipped - lo) / (hi - lo) * 100
    return scaled


def compute_composite_quality_score(df: pd.DataFrame) -> pd.DataFrame:
    """
    Composite Quality Score = 0.30*ROE_score + 0.25*FCF_score
                             + 0.25*ROCE_score + 0.20*DE_score
    Each component is winsorised (P10/P90) and scaled 0-100 across the
    full company-year universe before combining. DE_score is inverted
    (lower D/E = higher score) since low leverage is favourable.
    """
    roe_score = _winsorized_scale(df["return_on_equity_pct"])
    fcf_score = _winsorized_scale(df["free_cash_flow_cr"])
    roce_score = _winsorized_scale(df["return_on_capital_employed_pct"])
    de_score = 100 - _winsorized_scale(df["debt_to_equity"])  # invert: lower D/E -> higher score

    weighted_sum = pd.Series(0.0, index=df.index)
    weight_total = pd.Series(0.0, index=df.index)
    for score, weight in [(roe_score, 0.30), (fcf_score, 0.25), (roce_score, 0.25), (de_score, 0.20)]:
        present = score.notna()
        weighted_sum = weighted_sum + score.fillna(0) * weight * present
        weight_total = weight_total + weight * present

    composite = weighted_sum / weight_total.replace(0, np.nan)
    df["composite_quality_score"] = composite
    return df


def write_capital_allocation_csv(df: pd.DataFrame) -> Path:
    """Write capital allocation csv."""
    path = OUTPUT_DIR / "capital_allocation.csv"
    out = df[["company_id", "year", "cfo_sign", "cfi_sign", "cff_sign", "capital_allocation_pattern"]].rename(
        columns={"capital_allocation_pattern": "pattern_label"}
    )
    out.to_csv(path, index=False)
    logger.info("Wrote %s (%d rows)", path, len(out))
    return path


def write_to_sqlite(conn: sqlite3.Connection, df: pd.DataFrame):
    # Rename Sprint 1's supplementary staging table (preserve for Day 13 cross-check)
    """Write to sqlite."""
    existing = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='financial_ratios_raw'"
    ).fetchone()
    if not existing:
        conn.execute("ALTER TABLE financial_ratios RENAME TO financial_ratios_raw")
        logger.info("Renamed Sprint 1 staging table: financial_ratios -> financial_ratios_raw")

    conn.execute("DROP TABLE IF EXISTS financial_ratios")
    conn.executescript(FINANCIAL_RATIOS_SCHEMA)

    final_cols = [
        "company_id", "year",
        "net_profit_margin_pct", "operating_profit_margin_pct", "opm_cross_check_diff",
        "return_on_equity_pct", "return_on_capital_employed_pct", "roce_band", "return_on_assets_pct",
        "debt_to_equity", "high_leverage_flag", "interest_coverage", "icr_label", "icr_risk_flag",
        "net_debt_cr", "asset_turnover",
        "free_cash_flow_cr", "capex_cr", "capex_intensity_pct", "capex_intensity_label",
        "fcf_conversion_pct", "cfo_quality_score", "cfo_quality_label",
        "earnings_per_share", "book_value_per_share", "dividend_payout_ratio_pct",
        "total_debt_cr", "cash_from_operations_cr",
        "revenue_cagr_3yr", "revenue_cagr_3yr_flag", "revenue_cagr_5yr", "revenue_cagr_5yr_flag",
        "revenue_cagr_10yr", "revenue_cagr_10yr_flag",
        "pat_cagr_3yr", "pat_cagr_3yr_flag", "pat_cagr_5yr", "pat_cagr_5yr_flag",
        "pat_cagr_10yr", "pat_cagr_10yr_flag",
        "eps_cagr_3yr", "eps_cagr_3yr_flag", "eps_cagr_5yr", "eps_cagr_5yr_flag",
        "eps_cagr_10yr", "eps_cagr_10yr_flag",
        "composite_quality_score",
    ]
    out = df[final_cols].copy()
    out.to_sql("financial_ratios", conn, if_exists="append", index=False)
    conn.commit()
    logger.info("Wrote financial_ratios table: %d rows, %d KPI columns", len(out), len(final_cols) - 2)


def main():
    """Main."""
    logger.info("=== Ratio Engine — Sprint 2 Day 12: populating financial_ratios ===")
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        companies, pl, bs, cf = load_source_tables(conn)
        universe = build_universe(pl, bs, cf)
        logger.info("Universe: %d company-year rows (union of P&L/BS/CF)", len(universe))

        df = compute_row_level_ratios(universe, companies)
        df = compute_cfo_quality(df)
        df = compute_capital_allocation(df)
        df = compute_cagrs(df, pl)
        df = compute_composite_quality_score(df)

        write_capital_allocation_csv(df)
        write_to_sqlite(conn, df)

        conn.execute("PRAGMA foreign_keys = ON")
        fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        logger.info("Post-write FK check: %d violations", len(fk_violations))

        row_count = conn.execute("SELECT COUNT(*) FROM financial_ratios").fetchone()[0]
        logger.info("financial_ratios row count: %d (exit criterion: >= 1,100)", row_count)
        if row_count < 1100:
            logger.error("EXIT CRITERION FAILED: row count below 1,100")
        else:
            logger.info("EXIT CRITERION MET: row count >= 1,100")

        null_only_cols = []
        for col in df.columns:
            if col in ("company_id", "year"):
                continue
            if col in df.columns and df[col].notna().sum() == 0:
                null_only_cols.append(col)
        if null_only_cols:
            logger.warning("Columns with ALL nulls (potential issue): %s", null_only_cols)
        else:
            logger.info("No null-only KPI columns detected.")

    finally:
        conn.close()


if __name__ == "__main__":
    main()
