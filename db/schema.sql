-- =====================================================================
-- schema.sql — Nifty 100 Financial Intelligence Platform
-- SQLite 3.x | Sprint 1, Day 04 (Module 1 — Data Ingestion & ETL)
--
-- 12 staging tables, one per source Excel file (7 core + 5 supplementary).
-- companies.id is the single root primary key that every other table's
-- company_id foreign-keys against. All monetary values are Indian
-- Rupees, Crore, unless noted. year columns are normalised to 'YYYY-MM'.
--
-- NOTE ON TABLE COUNT: the project execution plan is internally
-- inconsistent about "10 tables" vs the 12 source files actually
-- delivered. This schema loads all 12 files as 12 traceable staging
-- tables — see src/etl/loader.py module docstring for the full
-- rationale. financial_ratios here is the *pre-computed* supplementary
-- table shipped with the raw data; Sprint 2 (Module 2 — Ratio Engine)
-- will build its own derived/validated ratio table on top of this.
-- =====================================================================

-- NOTE: foreign_keys PRAGMA is intentionally NOT set here. It is a
-- per-connection setting controlled by src/etl/loader.py: OFF during
-- bulk insert (to allow companies + children to load in one pass),
-- then turned ON and verified via PRAGMA foreign_key_check afterward.

-- ---------------------------------------------------------------------
-- 1. companies — Master Company Reference (root parent table)
-- ---------------------------------------------------------------------
CREATE TABLE companies (
    id                  TEXT PRIMARY KEY,          -- NSE ticker
    company_logo        TEXT,
    company_name        TEXT NOT NULL,
    chart_link          TEXT,
    about_company       TEXT,
    website             TEXT,
    nse_profile         TEXT,
    bse_profile         TEXT,
    face_value          REAL,
    book_value          REAL,
    roce_percentage     REAL,
    roe_percentage      REAL
);

-- ---------------------------------------------------------------------
-- 2. profitandloss — Annual P&L Statements
-- ---------------------------------------------------------------------
CREATE TABLE profitandloss (
    id                  INTEGER PRIMARY KEY,
    company_id          TEXT NOT NULL,
    year                TEXT NOT NULL,              -- 'YYYY-MM'
    sales               REAL,
    expenses            REAL,
    operating_profit    REAL,
    opm_percentage      REAL,
    other_income        REAL,
    interest            REAL,
    depreciation        REAL,
    profit_before_tax   REAL,
    tax_percentage      REAL,
    net_profit          REAL,
    eps                 REAL,
    dividend_payout     REAL,
    UNIQUE (company_id, year),
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

-- ---------------------------------------------------------------------
-- 3. balancesheet — Annual Balance Sheet
-- ---------------------------------------------------------------------
CREATE TABLE balancesheet (
    id                  INTEGER PRIMARY KEY,
    company_id          TEXT NOT NULL,
    year                TEXT NOT NULL,
    equity_capital      REAL,
    reserves            REAL,
    borrowings          REAL,
    other_liabilities   REAL,
    total_liabilities   REAL,
    fixed_assets        REAL,
    cwip                REAL,
    investments         REAL,
    other_asset         REAL,
    total_assets        REAL,
    UNIQUE (company_id, year),
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

-- ---------------------------------------------------------------------
-- 4. cashflow — Annual Cash Flow Statements
-- ---------------------------------------------------------------------
CREATE TABLE cashflow (
    id                  INTEGER PRIMARY KEY,
    company_id          TEXT NOT NULL,
    year                TEXT NOT NULL,
    operating_activity  REAL,
    investing_activity  REAL,
    financing_activity  REAL,
    net_cash_flow       REAL,
    UNIQUE (company_id, year),
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

-- ---------------------------------------------------------------------
-- 5. analysis — Pre-computed growth metrics (partial coverage, text)
-- ---------------------------------------------------------------------
CREATE TABLE analysis (
    id                          INTEGER PRIMARY KEY,
    company_id                  TEXT NOT NULL,
    compounded_sales_growth     TEXT,
    compounded_profit_growth    TEXT,
    stock_price_cagr            TEXT,
    roe                         TEXT,
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

-- ---------------------------------------------------------------------
-- 6. documents — Annual Report Repository
-- ---------------------------------------------------------------------
CREATE TABLE documents (
    id                  INTEGER PRIMARY KEY,
    company_id          TEXT NOT NULL,
    year                TEXT NOT NULL,               -- normalised from 'Year'
    annual_report       TEXT,
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

-- ---------------------------------------------------------------------
-- 7. prosandcons — Qualitative investment insights (partial coverage)
-- ---------------------------------------------------------------------
CREATE TABLE prosandcons (
    id                  INTEGER PRIMARY KEY,
    company_id          TEXT NOT NULL,
    pros                TEXT,
    cons                TEXT,
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

-- ---------------------------------------------------------------------
-- 8. sectors — Company sector mapping (supplementary, created)
-- ---------------------------------------------------------------------
CREATE TABLE sectors (
    id                      INTEGER PRIMARY KEY,
    company_id              TEXT NOT NULL UNIQUE,
    broad_sector            TEXT,
    sub_sector              TEXT,
    index_weight_pct        REAL,
    market_cap_category     TEXT,
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

-- ---------------------------------------------------------------------
-- 9. stock_prices — Monthly OHLCV price history (simulated)
-- ---------------------------------------------------------------------
CREATE TABLE stock_prices (
    id                  INTEGER PRIMARY KEY,
    company_id          TEXT NOT NULL,
    date                TEXT NOT NULL,               -- 'YYYY-MM-DD'
    open_price          REAL,
    high_price          REAL,
    low_price           REAL,
    close_price         REAL,
    volume              INTEGER,
    adjusted_close      REAL,
    UNIQUE (company_id, date),
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

-- ---------------------------------------------------------------------
-- 10. market_cap — Annual valuation multiples (simulated)
-- ---------------------------------------------------------------------
CREATE TABLE market_cap (
    id                          INTEGER PRIMARY KEY,
    company_id                  TEXT NOT NULL,
    year                        INTEGER NOT NULL,
    market_cap_crore            REAL,
    enterprise_value_crore      REAL,
    pe_ratio                    REAL,
    pb_ratio                    REAL,
    ev_ebitda                   REAL,
    dividend_yield_pct          REAL,
    UNIQUE (company_id, year),
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

-- ---------------------------------------------------------------------
-- 11. financial_ratios — Pre-computed KPI table (supplementary, as-shipped)
--     Sprint 2 recomputes/validates this from raw statements.
-- ---------------------------------------------------------------------
CREATE TABLE financial_ratios (
    id                              INTEGER PRIMARY KEY,
    company_id                      TEXT NOT NULL,
    year                             TEXT NOT NULL,
    net_profit_margin_pct           REAL,
    operating_profit_margin_pct     REAL,
    return_on_equity_pct            REAL,
    debt_to_equity                  REAL,
    interest_coverage               REAL,
    asset_turnover                  REAL,
    free_cash_flow_cr               REAL,
    capex_cr                        REAL,
    earnings_per_share              REAL,
    book_value_per_share            REAL,
    dividend_payout_ratio_pct       REAL,
    total_debt_cr                   REAL,
    cash_from_operations_cr         REAL,
    UNIQUE (company_id, year),
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

-- ---------------------------------------------------------------------
-- 12. peer_groups — Manually defined peer groups (M:N with companies)
-- ---------------------------------------------------------------------
CREATE TABLE peer_groups (
    id                  INTEGER PRIMARY KEY,
    peer_group_name     TEXT NOT NULL,
    company_id          TEXT NOT NULL,
    is_benchmark        INTEGER NOT NULL DEFAULT 0,  -- 0/1 boolean
    UNIQUE (peer_group_name, company_id),
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

-- ---------------------------------------------------------------------
-- Indexes to support common analytical join patterns (Section 7.3)
-- ---------------------------------------------------------------------
CREATE INDEX idx_pl_company_year        ON profitandloss(company_id, year);
CREATE INDEX idx_bs_company_year        ON balancesheet(company_id, year);
CREATE INDEX idx_cf_company_year        ON cashflow(company_id, year);
CREATE INDEX idx_fr_company_year        ON financial_ratios(company_id, year);
CREATE INDEX idx_mc_company_year        ON market_cap(company_id, year);
CREATE INDEX idx_sp_company_date        ON stock_prices(company_id, date);
CREATE INDEX idx_doc_company_year       ON documents(company_id, year);
CREATE INDEX idx_peer_group_name        ON peer_groups(peer_group_name);
CREATE INDEX idx_sectors_broad_sector   ON sectors(broad_sector);
