"""
cagr.py
========
Module 2 — CAGR Engine (Sprint 2, Day 10).

Compound Annual Growth Rate for revenue, PAT, and EPS across 3/5/10
year windows, with all 6 documented edge cases (Section 23.1 of the
project execution plan — "CAGR Edge Case Decision Table").

compute_cagr() never raises and never silently returns a misleading
number: every call returns a (value, flag) pair. flag is None on a
normal, trustworthy computation; otherwise it names exactly why the
CAGR was suppressed, and callers must store the flag alongside the
(then-None) value rather than discard it.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

# Canonical edge-case flags, matching Section 23.1 exactly
FLAG_DECLINE_TO_LOSS = "DECLINE_TO_LOSS"
FLAG_TURNAROUND = "TURNAROUND"
FLAG_BOTH_NEGATIVE = "BOTH_NEGATIVE"
FLAG_ZERO_BASE = "ZERO_BASE"
FLAG_INSUFFICIENT = "INSUFFICIENT"


def compute_cagr(start_value: Optional[float], end_value: Optional[float], n_years: int) -> Tuple[Optional[float], Optional[str]]:
    """
    CAGR = ((end / start) ** (1/n) - 1) * 100

    Returns (cagr_pct, flag):
        - (float, None)                     : normal computation
        - (None, 'DECLINE_TO_LOSS')          : base > 0, end < 0
        - (None, 'TURNAROUND')               : base < 0, end > 0
        - (None, 'BOTH_NEGATIVE')            : base < 0, end < 0
        - (None, 'ZERO_BASE')                : base == 0
        - (None, 'INSUFFICIENT')             : missing data / n_years < 1
    """
    if start_value is None or end_value is None or n_years is None or n_years < 1:
        return None, FLAG_INSUFFICIENT

    if start_value == 0:
        return None, FLAG_ZERO_BASE

    if start_value > 0 and end_value < 0:
        return None, FLAG_DECLINE_TO_LOSS

    if start_value < 0 and end_value > 0:
        return None, FLAG_TURNAROUND

    if start_value < 0 and end_value < 0:
        return None, FLAG_BOTH_NEGATIVE

    # Both positive (or start>0,end==0 / start>0,end>0) -> normal case
    cagr = ((end_value / start_value) ** (1 / n_years) - 1) * 100
    return cagr, None


def cagr_for_windows(
    year_value_pairs: List[Tuple[str, float]], windows=(3, 5, 10)
) -> dict:
    """
    Given a company's full (year, value) history sorted ascending by
    year, compute CAGR for each requested window (in years) ending at
    the latest available year.

    Returns a dict keyed by window, e.g.:
        {3: (cagr, flag), 5: (cagr, flag), 10: (cagr, flag)}

    If the company has fewer than `window` years of history, that
    window's result is (None, 'INSUFFICIENT').
    """
    results = {}
    if not year_value_pairs:
        for w in windows:
            results[w] = (None, FLAG_INSUFFICIENT)
        return results

    # sort ascending by year just in case
    pairs = sorted(year_value_pairs, key=lambda p: p[0])
    latest_year, latest_value = pairs[-1]

    for w in windows:
        if len(pairs) <= w:
            results[w] = (None, FLAG_INSUFFICIENT)
            continue
        start_year, start_value = pairs[-(w + 1)]
        results[w] = compute_cagr(start_value, latest_value, w)

    return results
