"""
cashflow_kpis.py
=================
Module 2 — Cash Flow KPIs & Capital Allocation Classifier (Sprint 2, Day 11).

Implements:
  - Free Cash Flow
  - CFO Quality Score (5-year average CFO/PAT)
  - CapEx Intensity
  - FCF Conversion Rate
  - 8-pattern capital allocation classifier based on the sign of
    (CFO, CFI, CFF)

NOTE ON THE 8-PATTERN TABLE: the project execution plan names 8 pattern
labels but two of them — "Reinvestor" and "Shareholder Returns" — share
the identical sign combination (+,-,-), sub-classified by whether CFO
is being returned to shareholders (proxied here by dividend payout
ratio). That leaves one of the 8 possible sign combinations,
(-,+,-) — CFO negative, CFI positive (asset sales), CFF negative (debt
repaid / dividends still paid) — with no label in the source doc. We
add "Downsizing / Deleveraging via Asset Sales" for that combination so
every company-year in the universe gets a label (a real-data
completeness requirement, since capital_allocation.csv must cover
every row). This addition is logged here and in the Sprint 2 retro,
following the same transparent-deviation approach used in Sprint 1.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

# ---------------------------------------------------------------------
# Day 11 — Cash Flow KPIs
# ---------------------------------------------------------------------

def free_cash_flow(operating_activity: float, investing_activity: float) -> float:
    """FCF = CFO + CFI. Negative values are allowed and meaningful."""
    return (operating_activity or 0) + (investing_activity or 0)


def cfo_quality_score(cfo_values: List[float], pat_values: List[float]) -> Optional[float]:
    """
    CFO Quality Score = mean(CFO_i / PAT_i) over up to 5 most recent
    years with PAT_i != 0. None if no valid (PAT != 0) years exist.
    """
    ratios = [cfo / pat for cfo, pat in zip(cfo_values, pat_values) if pat not in (0, None)]
    if not ratios:
        return None
    return sum(ratios) / len(ratios)


def cfo_quality_label(score: Optional[float]) -> str:
    """>1.0 = High Quality Earnings, 0.5-1.0 = Moderate, <0.5 = Accrual Risk."""
    if score is None:
        return "N/A"
    if score > 1.0:
        return "High Quality Earnings"
    if score >= 0.5:
        return "Moderate"
    return "Accrual Risk"


def capex_intensity(investing_activity: float, sales: float) -> Optional[float]:
    """CapEx Intensity = abs(investing_activity) / sales * 100. None if sales == 0."""
    if sales in (0, None) or sales == 0:
        return None
    return abs(investing_activity or 0) / sales * 100


def capex_intensity_label(intensity_pct: Optional[float]) -> str:
    """<3% = Asset Light, 3-8% = Moderate, >8% = Capital Intensive."""
    if intensity_pct is None:
        return "N/A"
    if intensity_pct < 3:
        return "Asset Light"
    if intensity_pct <= 8:
        return "Moderate"
    return "Capital Intensive"


def fcf_conversion_rate(fcf: float, operating_profit: float) -> Optional[float]:
    """FCF Conversion Rate = FCF / operating_profit * 100. None if operating_profit == 0."""
    if operating_profit in (0, None) or operating_profit == 0:
        return None
    return (fcf / operating_profit) * 100


# ---------------------------------------------------------------------
# Day 11 — Capital Allocation 8-Pattern Classifier
# ---------------------------------------------------------------------

def _sign(x: Optional[float]) -> str:
    """'+' or '-'. Returns None (unknown) when x is None — callers must
    NOT silently treat missing cash-flow data as negative.

    BUG FIX (Sprint 5 cross-sprint review): this used to return '-' for
    None, so a company-year with NO actual cashflow row (e.g. an
    interim/partial balance-sheet-only filing pulled into the Sprint 2
    universe via the P&L/BS/CF outer join) silently defaulted to
    (-,-,-) = 'Pre-Revenue' — a fabricated, real-sounding label
    generated from an absence of data. Confirmed impact: 101 of 1,156
    capital_allocation.csv rows (company-years with a balance-sheet
    entry but no matching cashflow-statement row — a stray '2024-09'
    interim filing present in balancesheet.xlsx but not in
    cashflow.xlsx/profitandloss.xlsx for the same company/period) were
    mislabelled 'Pre-Revenue' this way, including for companies like
    TCS, RELIANCE, and INFY that plainly are not pre-revenue. See
    docs/sprint_retros/sprint5_retro.md for the full count and fix.

    Checks for NaN as well as None: a DataFrame column built from a
    list of records containing a mix of None and float values gets
    silently coerced to float64 by pandas, turning every None into
    numpy NaN — `x is None` alone would miss exactly the case this
    function exists to catch."""
    if x is None:
        return None
    try:
        if x != x:  # NaN != NaN is True; cheapest NaN check, no pandas import needed here
            return None
    except TypeError:
        pass
    return "+" if x > 0 else "-"


def classify_capital_allocation(
    cfo: Optional[float], cfi: Optional[float], cff: Optional[float],
    dividend_payout_pct: Optional[float] = None,
) -> Tuple[str, str, str, str]:
    """
    Classifies a company-year into one of the capital-allocation
    patterns based on the sign of (CFO, CFI, CFF).

    Returns (cfo_sign, cfi_sign, cff_sign, pattern_label).
    If any of CFO/CFI/CFF is missing, returns pattern_label='No Data'
    instead of guessing — see the _sign() docstring for why.
    """
    s_cfo, s_cfi, s_cff = _sign(cfo), _sign(cfi), _sign(cff)

    if None in (s_cfo, s_cfi, s_cff):
        return s_cfo or "N/A", s_cfi or "N/A", s_cff or "N/A", "No Data"

    key = (s_cfo, s_cfi, s_cff)

    if key == ("+", "-", "-"):
        # Sub-classify by whether cash is mainly flowing back to shareholders
        if dividend_payout_pct is not None and dividend_payout_pct >= 40:
            label = "Shareholder Returns"
        else:
            label = "Reinvestor"
    elif key == ("+", "+", "-"):
        label = "Liquidating Assets"
    elif key == ("-", "+", "+"):
        label = "Distress Signal"
    elif key == ("-", "-", "+"):
        label = "Growth Funded by Debt"
    elif key == ("+", "+", "+"):
        label = "Cash Accumulator"
    elif key == ("-", "-", "-"):
        label = "Pre-Revenue"
    elif key == ("+", "-", "+"):
        label = "Mixed"
    elif key == ("-", "+", "-"):
        # Not named in the source doc — added for full 8-combination
        # coverage. See module docstring.
        label = "Downsizing / Deleveraging via Asset Sales"
    else:
        label = "Unclassified"

    return s_cfo, s_cfi, s_cff, label
