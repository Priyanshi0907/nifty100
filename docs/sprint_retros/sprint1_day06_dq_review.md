# Sprint 1 · Day 06 — Manual Data Quality Review

**Reviewer:** Data Analytics Division · Data Engineer
**Date:** Day 06 of Sprint 1
**Scope:** 5 randomly sampled companies (seed=42), cross-checked across
`profitandloss`, `balancesheet`, and `cashflow` for year coverage and
basic plausibility.

## Sample

| Company | Name | P&L years | BS years | CF years | Meets ≥5yr (DQ-16)? |
|---|---|---|---|---|---|
| SUNPHARMA | Sun Pharmaceuticals Industries Ltd | 12 (2013–2024) | 13 (2013–2024) | 12 (2013–2024) | ✅ |
| BAJFINANCE | Bajaj Finance Ltd | 10 (2015–2024) | 11 (2015–2024) | 10 (2015–2024) | ✅ |
| ADANIGREEN | Adani Green Energy Ltd | 8 (2017–2024) | 9 (2017–2024) | 8 (2017–2024) | ✅ |
| HAL | Hindustan Aeronautics Ltd | 12 (2013–2024) | 10 (2016–2024) | 8 (2017–2024) | ✅ |
| EICHERMOT | Eicher Motors Ltd | 12 (2012–2024) | 13 (2012–2024) | 12 (2012–2024) | ✅ |

## Findings

1. **Balance sheet integrity** — all 5 sampled companies balance exactly
   (`total_assets == total_liabilities`) in their latest reported year,
   consistent with the platform-wide DQ-04/DQ-15 results (0 of 1,140
   balance sheet rows fail the 1% tolerance check; 0 fail exact match).

2. **Year coverage** — all 5 companies clear the DQ-16 minimum of 5 years
   across all three statements. ADANIGREEN has the shortest history
   (8 years), which is expected — it's a newer listing.

3. **Anomaly — HAL total assets look implausibly low.** HAL's latest
   balance sheet (2024-09) shows `total_assets = ₹476 Cr` against P&L
   sales of `₹30,381 Cr` for FY24 — an asset-to-sales ratio far below
   what's plausible for a capital-intensive aerospace manufacturer (peer
   companies in the sample show total assets well in excess of annual
   sales, or at least in the same order of magnitude). This does **not**
   trip DQ-04 (assets still equal liabilities, so the row is internally
   consistent) but is a **source-data plausibility issue**, not a loader
   bug — the raw `balancesheet.xlsx` value for HAL is what was loaded
   verbatim. Recommend: flag to the source data provider for
   verification before Sprint 2 ratio computation, since HAL's ROCE/ROA/
   Asset Turnover ratios will be wildly distorted by this figure.
   *No loader code change required — this is a data-value, not a
   pipeline, defect.*

4. **No loader bugs found** during this review — normalisation
   (`normalize_year`, `normalize_ticker`), deduplication, and FK-orphan
   filtering behaved as expected across all 5 companies' full history.

## Action Items

- [x] Confirmed 0 loader bugs — no re-run of `make load` required.
- [ ] Escalate HAL total_assets anomaly to source-data owner (tracked
      for Sprint 2 ratio-engine review; ROCE/Asset Turnover for HAL
      should be treated as low-confidence until resolved).
- [x] DQ-16 short-history companies (< 5yr) captured in
      `output/validation_failures.csv` for full-universe visibility
      beyond this 5-company sample.
