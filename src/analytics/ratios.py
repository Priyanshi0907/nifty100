"""
ratios.py
=========
Module 2 — Financial Ratio Engine (Sprint 2, Day 08-09).

Pure, unit-testable functions for profitability, leverage, and
efficiency ratios. Every function follows the edge-case contract from
the project execution plan (Section 13, KPI Reference): return None
(not 0, not NaN, not an exception) whenever the denominator makes the
ratio mathematically meaningless.

These functions operate on plain Python/float scalars so they can be
unit tested in isolation (tests/kpi/test_ratios.py) and are then
vectorised over the full universe in populate_financial_ratios.py.
"""

from __future__ import annotations

from typing import Optional


# ---------------------------------------------------------------------
# Day 08 — Profitability Ratios
# ---------------------------------------------------------------------

def net_profit_margin(net_profit: float, sales: float) -> Optional[float]:
    """NPM = net_profit / sales * 100. None if sales == 0."""
    if sales in (0, None) or sales == 0:
        return None
    return (net_profit / sales) * 100


def operating_profit_margin(operating_profit: float, sales: float) -> Optional[float]:
    """OPM = operating_profit / sales * 100. None if sales == 0."""
    if sales in (0, None) or sales == 0:
        return None
    return (operating_profit / sales) * 100


def opm_cross_check(computed_opm: Optional[float], reported_opm_percentage: Optional[float]) -> Optional[float]:
    """
    Returns the absolute difference between the computed OPM and the
    source-reported opm_percentage field, or None if either is missing.
    Caller logs a DQ-style warning if this exceeds 1.0 (percentage points).
    """
    if computed_opm is None or reported_opm_percentage is None:
        return None
    return abs(computed_opm - reported_opm_percentage)


def return_on_equity(net_profit: float, equity_capital: float, reserves: float) -> Optional[float]:
    """ROE = net_profit / (equity_capital + reserves) * 100. None if equity+reserves <= 0."""
    equity = (equity_capital or 0) + (reserves or 0)
    if equity <= 0:
        return None
    return (net_profit / equity) * 100


def ebit(operating_profit: float, depreciation: float) -> float:
    """EBIT = operating_profit - depreciation (per KPI Reference, Section 13)."""
    return (operating_profit or 0) - (depreciation or 0)


def return_on_capital_employed(
    ebit_value: float, equity_capital: float, reserves: float, borrowings: float
) -> Optional[float]:
    """
    ROCE = EBIT / (equity + reserves + borrowings) * 100.
    None if capital employed <= 0.

    For companies in the Financials broad_sector, callers should compare
    this value against a sector-relative benchmark rather than the
    universal >15%/>25% thresholds (see apply_sector_relative_roce_band).
    """
    capital_employed = (equity_capital or 0) + (reserves or 0) + (borrowings or 0)
    if capital_employed <= 0:
        return None
    return (ebit_value / capital_employed) * 100


def apply_sector_relative_roce_band(roce_pct: Optional[float], is_financials_sector: bool,
                                     sector_median_roce: Optional[float] = None) -> str:
    """
    Returns a qualitative band label for ROCE. Financials-sector
    companies are judged against the sector median (sector-relative
    benchmark) instead of the universal >15%/>25% thresholds, since
    high leverage / low fixed-asset intensity makes absolute ROCE
    thresholds structurally misleading for banks/NBFCs/insurers.
    """
    if roce_pct is None:
        return "N/A"
    if is_financials_sector:
        if sector_median_roce is None:
            return "Sector-Relative (benchmark unavailable)"
        if roce_pct >= sector_median_roce * 1.15:
            return "Above Sector Median"
        if roce_pct <= sector_median_roce * 0.85:
            return "Below Sector Median"
        return "In Line With Sector"
    # universal thresholds for non-financials
    if roce_pct > 25:
        return "Excellent"
    if roce_pct > 15:
        return "Good"
    return "Below Benchmark"


def return_on_assets(net_profit: float, total_assets: float) -> Optional[float]:
    """ROA = net_profit / total_assets * 100. None if total_assets == 0."""
    if total_assets in (0, None) or total_assets == 0:
        return None
    return (net_profit / total_assets) * 100


# ---------------------------------------------------------------------
# Day 09 — Leverage & Efficiency Ratios
# ---------------------------------------------------------------------

def debt_to_equity(borrowings: float, equity_capital: float, reserves: float) -> float:
    """
    D/E = borrowings / (equity_capital + reserves).
    Returns 0 (not None) if borrowings == 0 — a debt-free company has a
    perfectly well-defined D/E of zero, unlike ICR which is undefined
    when interest == 0.
    """
    borrowings = borrowings or 0
    if borrowings == 0:
        return 0.0
    equity = (equity_capital or 0) + (reserves or 0)
    if equity <= 0:
        # Negative/zero equity with non-zero debt: D/E is not economically
        # meaningful (infinite/undefined leverage) — flag via None here,
        # the caller should treat this as a data-quality flag, not a 0.
        return None
    return borrowings / equity


def high_leverage_flag(de_ratio: Optional[float], is_financials_sector: bool) -> bool:
    """True if D/E > 5 AND the company is NOT in the Financials sector.
    Financials are structurally high-leverage, so the flag is suppressed there."""
    if de_ratio is None or is_financials_sector:
        return False
    return de_ratio > 5


def interest_coverage_ratio(operating_profit: float, other_income: float, interest: float) -> Optional[float]:
    """ICR = (operating_profit + other_income) / interest. None if interest == 0 (debt-free)."""
    interest = interest or 0
    if interest == 0:
        return None
    return ((operating_profit or 0) + (other_income or 0)) / interest


def icr_label(icr: Optional[float], interest: Optional[float] = None) -> str:
    """
    Display label for ICR.
    - 'Debt Free' only when interest is genuinely 0 (a real, known fact).
    - 'N/A' when ICR is None for any other reason (e.g. missing
      operating_profit/other_income data for that period) — conflating
      this with 'Debt Free' would misrepresent companies with simply
      incomplete data as having no debt.
    - otherwise the formatted numeric ratio.
    """
    if icr is None:
        if interest == 0:
            return "Debt Free"
        return "N/A"
    return f"{icr:.2f}x"


def icr_risk_flag(icr: Optional[float]) -> bool:
    """True if ICR < 1.5 — company may struggle to cover interest payments.
    Debt-free companies (ICR is None) are never at risk by definition."""
    if icr is None:
        return False
    return icr < 1.5


def net_debt(borrowings: float, investments: float) -> float:
    """Net Debt = borrowings - investments (investments used as a liquid-asset proxy)."""
    return (borrowings or 0) - (investments or 0)


def asset_turnover(sales: float, total_assets: float) -> Optional[float]:
    """Asset Turnover = sales / total_assets. None if total_assets == 0."""
    if total_assets in (0, None) or total_assets == 0:
        return None
    return sales / total_assets
