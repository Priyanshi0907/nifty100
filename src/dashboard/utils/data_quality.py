"""
data_quality.py
=================
Sprint 4 — consolidated registry of known, confirmed data-quality
issues discovered across Sprints 1-4. Used by dashboard pages to show
an honest, visible caveat for affected tickers rather than silently
displaying wrong or misleading information.

This does NOT alter any underlying data — it only flags it. Fixing
source data is out of scope for this platform; flagging it clearly to
the analyst is not.

Each entry: ticker -> (short_reason, detail, discovered_in)
"""

from __future__ import annotations

KNOWN_DATA_ISSUES = {
    "BEL": (
        "Implausible ROCE/ROE",
        "ROCE/ROE computed in the thousands of percent due to a near-zero "
        "balance-sheet capital-employed denominator. Formula is correct; "
        "the input balance sheet figure is suspect.",
        "Sprint 2 (Day 13 edge case log)",
    ),
    "HAL": (
        "Implausible ROCE/ROE + tiny total_assets",
        "Total assets (\u20b9476 Cr) is implausibly small relative to \u20b930,381 Cr "
        "in FY24 sales, distorting every balance-sheet-denominator ratio "
        "(ROCE, ROE, Asset Turnover, D/E).",
        "Sprint 1 (Day 06 manual DQ review), confirmed Sprint 2-3",
    ),
    "INDIGO": (
        "Implausible ROCE/ROE",
        "Same root cause as BEL/HAL \u2014 a near-zero balance-sheet "
        "denominator inflates ROCE/ROE into the hundreds of percent.",
        "Sprint 2 (Day 13 edge case log), confirmed Sprint 3",
    ),
    "SBIN": (
        "Missing balance sheet data",
        "Zero balancesheet.xlsx rows across all 12 years of available "
        "P&L/cash-flow history \u2014 ROE, ROCE, D/E, Asset Turnover, Net Debt, "
        "and Book Value/Share are all unavailable, not zero.",
        "Sprint 3 (screener snapshot build)",
    ),
    "ABB": (
        "Company name/description mismatch",
        "company_name ('Abbott India Ltd') and about_company (a pharma "
        "description) do not match this ticker's actual identity \u2014 ABB on "
        "NSE is ABB India Ltd, an engineering/automation company, "
        "consistent with its own sector classification here "
        "(Industrials / Capital Goods). The source companies.xlsx row "
        "appears to have been populated with another company's data.",
        "Sprint 4 (Day 23 Profile screen build)",
    ),
    "LT": (
        "about_company field is unrelated content",
        "The about_company field for Larsen & Toubro Ltd contains a "
        "description of the country Lithuania, not the company. "
        "company_name and sector classification are correct; only the "
        "description text is wrong.",
        "Sprint 4 (Day 23 Profile screen build)",
    ),
}


def get_data_quality_warning(ticker: str):
    """Returns (short_reason, detail, discovered_in) or None if the
    ticker has no known flagged issue."""
    return KNOWN_DATA_ISSUES.get(ticker)
