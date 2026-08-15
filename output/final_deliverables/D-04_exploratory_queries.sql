-- =====================================================================
-- exploratory_queries.sql
-- Sprint 1, Day 07 — Sprint Wrap-Up deliverable.
-- 10 exploratory SQL queries against nifty100.db: row counts, nulls,
-- and year coverage per company. Run with:
--     sqlite3 data/nifty100.db < notebooks/exploratory_queries.sql
-- =====================================================================

-- 1. Row counts for every table (sanity check vs load_audit.csv)
SELECT 'companies' AS table_name, COUNT(*) AS row_count FROM companies
UNION ALL SELECT 'profitandloss', COUNT(*) FROM profitandloss
UNION ALL SELECT 'balancesheet', COUNT(*) FROM balancesheet
UNION ALL SELECT 'cashflow', COUNT(*) FROM cashflow
UNION ALL SELECT 'analysis', COUNT(*) FROM analysis
UNION ALL SELECT 'documents', COUNT(*) FROM documents
UNION ALL SELECT 'prosandcons', COUNT(*) FROM prosandcons
UNION ALL SELECT 'sectors', COUNT(*) FROM sectors
UNION ALL SELECT 'stock_prices', COUNT(*) FROM stock_prices
UNION ALL SELECT 'market_cap', COUNT(*) FROM market_cap
UNION ALL SELECT 'financial_ratios', COUNT(*) FROM financial_ratios
UNION ALL SELECT 'peer_groups', COUNT(*) FROM peer_groups;

-- 2. Null / missing-value audit on companies (key display fields)
SELECT
    SUM(CASE WHEN company_logo   IS NULL THEN 1 ELSE 0 END) AS null_logo,
    SUM(CASE WHEN about_company  IS NULL THEN 1 ELSE 0 END) AS null_about,
    SUM(CASE WHEN website        IS NULL THEN 1 ELSE 0 END) AS null_website,
    SUM(CASE WHEN book_value     IS NULL THEN 1 ELSE 0 END) AS null_book_value,
    SUM(CASE WHEN roce_percentage IS NULL THEN 1 ELSE 0 END) AS null_roce,
    SUM(CASE WHEN roe_percentage  IS NULL THEN 1 ELSE 0 END) AS null_roe
FROM companies;

-- 3. Year coverage per company — profitandloss (years available, min/max)
SELECT company_id,
       COUNT(DISTINCT year) AS years_available,
       MIN(year) AS earliest_year,
       MAX(year) AS latest_year
FROM profitandloss
GROUP BY company_id
ORDER BY years_available ASC
LIMIT 15;

-- 4. Companies with fewer than 5 years of P&L history (DQ-16 candidates)
SELECT company_id, COUNT(DISTINCT year) AS years_available
FROM profitandloss
GROUP BY company_id
HAVING COUNT(DISTINCT year) < 5
ORDER BY years_available ASC;

-- 5. Distribution of financial-year-end months across companies
--    (most Indian companies close in March; a handful close in Dec/Jun/Sep)
SELECT SUBSTR(year, 6, 2) AS fy_end_month, COUNT(*) AS row_count
FROM profitandloss
GROUP BY fy_end_month
ORDER BY row_count DESC;

-- 6. Sector coverage — company count and average index weight per broad sector
SELECT broad_sector,
       COUNT(*) AS company_count,
       ROUND(AVG(index_weight_pct), 2) AS avg_index_weight_pct
FROM sectors
GROUP BY broad_sector
ORDER BY company_count DESC;

-- 7. Balance-sheet integrity spot check: worst 10 mismatches (assets vs liabilities)
SELECT company_id, year, total_assets, total_liabilities,
       ROUND(ABS(total_assets - total_liabilities) * 100.0 / NULLIF(total_assets, 0), 3) AS diff_pct
FROM balancesheet
ORDER BY diff_pct DESC
LIMIT 10;

-- 8. Companies present in child tables but absent from companies master
--    (FK-orphan check — should return 0 rows post-load; see parse_failures.csv for the list)
SELECT DISTINCT p.company_id
FROM profitandloss p
LEFT JOIN companies c ON p.company_id = c.id
WHERE c.id IS NULL;

-- 9. Documents (annual report) coverage per company — link count and null/blank rate
SELECT c.id AS company_id,
       COUNT(d.id) AS report_links,
       SUM(CASE WHEN d.annual_report IS NULL THEN 1 ELSE 0 END) AS null_links
FROM companies c
LEFT JOIN documents d ON c.id = d.company_id
GROUP BY c.id
ORDER BY report_links ASC
LIMIT 15;

-- 10. Peer group coverage — how many of the 92 companies belong to a defined peer group
SELECT
    (SELECT COUNT(DISTINCT company_id) FROM peer_groups) AS companies_in_a_peer_group,
    (SELECT COUNT(*) FROM companies) AS total_companies,
    ROUND(
        (SELECT COUNT(DISTINCT company_id) FROM peer_groups) * 100.0 /
        (SELECT COUNT(*) FROM companies), 1
    ) AS coverage_pct;
