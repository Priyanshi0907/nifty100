"""
loader.py
=========
Module 1 — Data Ingestion & ETL (Sprint 1, Day 02 / Day 05).

Reads all 7 core + 5 supplementary Excel files, applies field
normalisation (normalize_year / normalize_ticker), deduplicates
time-series tables on (company_id, year), and loads everything into a
single SQLite database (data/nifty100.db).

Design decision — table count: the source project document is internally
inconsistent about whether the platform has "10 tables" or 11-12 (the
named list of tables differs between the Module 1 summary paragraph and
the sprint deliverables bullet list, and both omit at least one of the
12 real source files). Rather than silently drop a file to hit a
headline number, this loader takes the traceable, defensible approach:
every one of the 12 source files becomes its own staging table
(1:1 file -> table). This preserves full lineage and matches the
Day 05 task ("Full Data Load — All 12 Files") and the Entity-Relationship
Map (Section 7), which references market_cap and financial_ratios as
first-class child tables of companies. This decision is logged to
load_audit.csv for transparency.

Usage
-----
    python src/etl/loader.py
    # or: make load
"""

from __future__ import annotations

import logging
import sqlite3
import time
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

from normaliser import normalize_ticker, normalize_year

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger("etl.loader")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
SUPP_DIR = PROJECT_ROOT / "data" / "supporting"
DB_PATH = PROJECT_ROOT / "data" / "nifty100.db"
OUTPUT_DIR = PROJECT_ROOT / "output"
SCHEMA_PATH = PROJECT_ROOT / "db" / "schema.sql"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Core files use header=1 (row 0 is a title/metadata row). Supplementary
# files use header=0. Every file has a company_id (or 'id' for companies
# itself) column that must be ticker-normalised.
CORE_FILES = [
    "companies", "profitandloss", "balancesheet", "cashflow",
    "analysis", "documents", "prosandcons",
]
SUPP_FILES = ["sectors", "stock_prices", "market_cap", "financial_ratios", "peer_groups"]

# Tables keyed by (company_id, year) that must be deduplicated (DQ-02) and
# year-normalised (DQ-07). 'documents' uses 'Year' (capital Y) and
# 'market_cap'/'financial_ratios'/'stock_prices' use plain integer years
# or dates rather than the messy Screener-style labels, so they are
# handled with lighter-touch normalisation (see _load_single_file).
YEAR_COLUMN = {
    "profitandloss": "year",
    "balancesheet": "year",
    "cashflow": "year",
    "documents": "Year",
    "financial_ratios": "year",
}

TICKER_COLUMN = {
    "companies": "id",
    "profitandloss": "company_id",
    "balancesheet": "company_id",
    "cashflow": "company_id",
    "analysis": "company_id",
    "documents": "company_id",
    "prosandcons": "company_id",
    "sectors": "company_id",
    "stock_prices": "company_id",
    "market_cap": "company_id",
    "financial_ratios": "company_id",
    "peer_groups": "company_id",
}

# rows are considered time-series and get deduped on (company_id, year)
DEDUP_ON_YEAR = {"profitandloss", "balancesheet", "cashflow", "financial_ratios"}


def _read_raw(name: str) -> pd.DataFrame:
    """Read a single source Excel file with the correct header row."""
    if name in CORE_FILES:
        path = RAW_DIR / f"{name}.xlsx"
        df = pd.read_excel(path, header=1)
    else:
        path = SUPP_DIR / f"{name}.xlsx"
        df = pd.read_excel(path, header=0)
    return df


def _normalise_ticker_column(df: pd.DataFrame, col: str) -> Tuple[pd.DataFrame, List[dict]]:
    """Apply normalize_ticker() to a column; split good rows from rejects."""
    rejects: List[dict] = []
    normalised = []
    keep_mask = []

    for raw_val in df[col]:
        clean, err = normalize_ticker(raw_val)
        if err:
            rejects.append({"field": col, "raw_value": raw_val, "reason": err})
            keep_mask.append(False)
            normalised.append(None)
        else:
            keep_mask.append(True)
            normalised.append(clean)

    df = df.copy()
    df["_ticker_ok"] = keep_mask
    df[col] = normalised
    clean_df = df[df["_ticker_ok"]].drop(columns=["_ticker_ok"]).reset_index(drop=True)
    return clean_df, rejects


def _normalise_year_column(df: pd.DataFrame, col: str) -> Tuple[pd.DataFrame, List[dict]]:
    """Apply normalize_year() to a column; split good rows from rejects."""
    rejects: List[dict] = []
    normalised = []
    keep_mask = []

    for raw_val in df[col]:
        clean, err = normalize_year(raw_val)
        if err:
            rejects.append({"field": col, "raw_value": raw_val, "reason": err})
            keep_mask.append(False)
            normalised.append(None)
        else:
            keep_mask.append(True)
            normalised.append(clean)

    df = df.copy()
    df["_year_ok"] = keep_mask
    df[col] = normalised
    clean_df = df[df["_year_ok"]].drop(columns=["_year_ok"]).reset_index(drop=True)
    return clean_df, rejects


def load_single_file(name: str) -> Tuple[pd.DataFrame, dict]:
    """
    Load, normalise, and deduplicate a single source file.

    Returns
    -------
    (clean_dataframe, stats_dict)
    """
    t0 = time.time()
    raw_df = _read_raw(name)
    rows_in = len(raw_df)
    all_rejects: List[dict] = []

    df = raw_df.copy()

    # 1. Ticker normalisation
    ticker_col = TICKER_COLUMN.get(name)
    if ticker_col and ticker_col in df.columns:
        df, ticker_rejects = _normalise_ticker_column(df, ticker_col)
        all_rejects.extend(ticker_rejects)

    # 2. Year normalisation (only for the messy Screener-style year labels)
    year_col = YEAR_COLUMN.get(name)
    if year_col and year_col in df.columns:
        df, year_rejects = _normalise_year_column(df, year_col)
        all_rejects.extend(year_rejects)

    # 3. Deduplication on (company_id, year) for time-series tables
    duplicates_removed = 0
    if name in DEDUP_ON_YEAR:
        key_cols = ["company_id", "year"]
        before = len(df)
        df = df.sort_values("id").drop_duplicates(subset=key_cols, keep="last")
        df = df.reset_index(drop=True)
        duplicates_removed = before - len(df)

    # 4. Whitespace-strip all remaining object/string columns for hygiene
    for c in df.columns:
        if df[c].dtype == object:
            df[c] = df[c].apply(lambda v: v.strip() if isinstance(v, str) else v)

    runtime_s = round(time.time() - t0, 3)
    rows_out = len(df)
    stats = {
        "table": name,
        "rows_in": rows_in,
        "rows_out": rows_out,
        "rejected": rows_in - rows_out if name != "companies" else rows_in - rows_out,
        "duplicates_removed": duplicates_removed,
        "runtime_s": runtime_s,
        "timestamp": pd.Timestamp.now().isoformat(timespec="seconds"),
    }

    logger.info(
        "Loaded %-16s rows_in=%-5d rows_out=%-5d rejected=%-4d dupes=%-4d (%.3fs)",
        name, rows_in, rows_out, stats["rejected"], duplicates_removed, runtime_s,
    )

    return df, stats, all_rejects


RENAME_MAP = {
    "documents": {"Year": "year", "Annual_Report": "annual_report"},
}

# Columns whose values should be coerced to a specific dtype before load
# (e.g. Python bool -> SQLite 0/1 integer for peer_groups.is_benchmark)
BOOL_COLUMNS = {
    "peer_groups": ["is_benchmark"],
}


def _apply_schema_alignment(name: str, df: pd.DataFrame) -> pd.DataFrame:
    """Rename columns and coerce dtypes so the DataFrame matches schema.sql exactly."""
    df = df.copy()
    rename = RENAME_MAP.get(name)
    if rename:
        df = df.rename(columns=rename)
    for col in BOOL_COLUMNS.get(name, []):
        if col in df.columns:
            df[col] = df[col].astype(bool).astype(int)
    return df


def enforce_fk_integrity(
    tables: Dict[str, pd.DataFrame], reject_rows: List[dict]
) -> Dict[str, pd.DataFrame]:
    """
    DQ-03 (FK Integrity): every company_id in a child table must exist in
    companies.id. companies.xlsx was filtered down to 92 Nifty 100
    constituents (per the project doc's "data availability filter"), but
    several child tables still carry rows for tickers outside that
    92-company universe (e.g. WIPRO, ZOMATO, VEDL, ULTRACEMCO,
    UNIONBANK). Those orphan rows are rejected here and logged, so that
    PRAGMA foreign_key_check returns 0 rows after load — a hard exit
    criterion for Sprint 1.
    """
    valid_ids = set(tables["companies"]["id"])
    for name, df in tables.items():
        if name == "companies" or "company_id" not in df.columns:
            continue
        orphan_mask = ~df["company_id"].isin(valid_ids)
        n_orphans = int(orphan_mask.sum())
        if n_orphans:
            orphan_ids = sorted(df.loc[orphan_mask, "company_id"].unique().tolist())
            for oid in orphan_ids:
                reject_rows.append({
                    "table": name,
                    "field": "company_id",
                    "raw_value": oid,
                    "reason": "FK_ORPHAN",
                })
            tables[name] = df.loc[~orphan_mask].reset_index(drop=True)
            logger.warning(
                "DQ-03 FK integrity: rejected %d orphan row(s) from %s "
                "(company_id not in companies master): %s",
                n_orphans, name, orphan_ids,
            )
    return tables


def load_all() -> Tuple[Dict[str, pd.DataFrame], List[dict], List[dict]]:
    """Load every one of the 12 source files. Returns (tables, audit_rows, reject_rows)."""
    tables: Dict[str, pd.DataFrame] = {}
    audit_rows: List[dict] = []
    reject_rows: List[dict] = []

    load_order = CORE_FILES + SUPP_FILES  # companies first (parent), then children
    for name in load_order:
        df, stats, rejects = load_single_file(name)
        df = _apply_schema_alignment(name, df)
        tables[name] = df
        audit_rows.append(stats)
        for r in rejects:
            r_row = dict(r)
            r_row["table"] = name
            reject_rows.append(r_row)

    tables = enforce_fk_integrity(tables, reject_rows)

    # Reconcile audit rows_out / rejected counts after FK-orphan filtering
    for stats in audit_rows:
        name = stats["table"]
        final_rows = len(tables[name])
        stats["rejected"] += stats["rows_out"] - final_rows
        stats["rows_out"] = final_rows

    return tables, audit_rows, reject_rows


def write_to_sqlite(tables: Dict[str, pd.DataFrame]) -> None:
    """Create schema.sql-defined tables and bulk-load the cleaned DataFrames."""
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA foreign_keys = OFF")  # off during bulk load, verified after
        schema_sql = SCHEMA_PATH.read_text()
        conn.executescript(schema_sql)

        for name, df in tables.items():
            df.to_sql(name, conn, if_exists="append", index=False)

        conn.commit()

        # Re-enable and verify FK integrity after full load
        conn.execute("PRAGMA foreign_keys = ON")
        fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_violations:
            logger.warning("PRAGMA foreign_key_check returned %d violation(s)", len(fk_violations))
        else:
            logger.info("PRAGMA foreign_key_check -> 0 rows (FK integrity OK)")
    finally:
        conn.close()


def write_audit_csv(audit_rows: List[dict]) -> Path:
    """Write audit csv."""
    path = OUTPUT_DIR / "load_audit.csv"
    audit_df = pd.DataFrame(audit_rows)
    audit_df = audit_df[
        ["table", "rows_in", "rows_out", "rejected", "duplicates_removed", "runtime_s", "timestamp"]
    ]
    audit_df.to_csv(path, index=False)
    logger.info("Wrote %s (%d tables)", path, len(audit_df))
    return path


def write_parse_failures_csv(reject_rows: List[dict]) -> Path:
    """Write parse failures csv."""
    path = OUTPUT_DIR / "parse_failures.csv"
    if reject_rows:
        rej_df = pd.DataFrame(reject_rows)[["table", "field", "raw_value", "reason"]]
    else:
        rej_df = pd.DataFrame(columns=["table", "field", "raw_value", "reason"])
    rej_df.to_csv(path, index=False)
    logger.info("Wrote %s (%d rejected rows)", path, len(rej_df))
    return path


def main():
    """Main."""
    logger.info("=== Nifty 100 ETL — Full Load Starting ===")
    logger.info("Design note: loading all 12 source files as 12 traceable staging "
                "tables (see loader.py module docstring for rationale).")

    tables, audit_rows, reject_rows = load_all()
    write_to_sqlite(tables)
    write_audit_csv(audit_rows)
    write_parse_failures_csv(reject_rows)

    logger.info("=== Load complete: %s ===", DB_PATH)
    logger.info("companies rows: %d (expected 92)", len(tables["companies"]))
    logger.info("profitandloss rows: %d (expected ~1276)", len(tables["profitandloss"]))
    logger.info("balancesheet rows: %d (expected ~1312)", len(tables["balancesheet"]))
    logger.info("cashflow rows: %d (expected ~1187)", len(tables["cashflow"]))
    logger.info("stock_prices rows: %d (expected 5520)", len(tables["stock_prices"]))


if __name__ == "__main__":
    main()
