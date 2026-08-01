"""
normaliser.py
=============
Field-level normalisation utilities for the Nifty 100 Financial Intelligence
Platform ETL pipeline.

Two public functions, per the project execution plan (Section 9, Module 1):

    normalize_year(raw)    -> (normalized_str | None, error_reason | None)
    normalize_ticker(raw)  -> (normalized_str | None, error_reason | None)

Both functions return a 2-tuple: the cleaned value (or None if the row
should be rejected) and a machine-readable rejection reason (or None if
the value normalised successfully). This lets the loader log every
rejection to validation_failures.csv / parse_failures.csv without raising.

Design note: the raw source data is genuinely messy (mixed "Mon YYYY",
"Mon-YY", plain "YYYY", "TTM", interim/partial-year labels such as
"Mar 2016 9m", and stray numeric glitches such as "2024.5"). Rather than
guess at ambiguous formats, normalize_year() only accepts patterns that
map unambiguously to a financial year-end month, and rejects everything
else per DQ-07 (Year Format rule).
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

MONTH_MAP = {
    "jan": "01", "feb": "02", "mar": "03", "apr": "04",
    "may": "05", "jun": "06", "jul": "07", "aug": "08",
    "sep": "09", "oct": "10", "nov": "11", "dec": "12",
}

# Already-normalised form: YYYY-MM
_RE_NORMALISED = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")

# "Mar 2014", "Dec-2012", "Sep2011"  -> month name/abbrev + 4-digit year
_RE_MON_YYYY = re.compile(r"^([A-Za-z]{3,9})[\s\-]*([0-9]{4})$")

# "Mar-24", "Mar24", "Mar 24"        -> month name/abbrev + 2-digit year
_RE_MON_YY = re.compile(r"^([A-Za-z]{3,9})[\s\-]*([0-9]{2})$")

# "2023", "2024"                     -> bare 4-digit year (assume Mar FY close)
_RE_YEAR_ONLY = re.compile(r"^[0-9]{4}$")

# "FY23", "FY 2023", "FY24"          -> fiscal year shorthand
_RE_FY = re.compile(r"^FY[\s\-]?([0-9]{2,4})$", re.IGNORECASE)


def normalize_year(raw) -> Tuple[Optional[str], Optional[str]]:
    """
    Normalise a raw 'year' field to the canonical 'YYYY-MM' format used
    throughout the platform (financial-year-end month, e.g. '2023-03').

    Returns
    -------
    (normalized_value, error_reason)
        normalized_value : str in 'YYYY-MM' form, or None on failure
        error_reason      : None on success, else one of:
            'NULL_VALUE', 'PARSE_ERROR', 'UNKNOWN_MONTH', 'OUT_OF_RANGE'
    """
    if raw is None:
        return None, "NULL_VALUE"

    s = str(raw).strip()
    if s == "" or s.lower() in {"nan", "none", "nat"}:
        return None, "NULL_VALUE"

    # Reject known non-annual labels outright (TTM = trailing twelve months,
    # not a fixed financial year-end; interim labels like "9m" likewise).
    if s.upper() == "TTM":
        return None, "PARSE_ERROR"

    # Already normalised
    if _RE_NORMALISED.match(s):
        year = int(s[:4])
        if 1990 <= year <= 2035:
            return s, None
        return None, "OUT_OF_RANGE"

    # "Mon YYYY" / "Mon-YYYY"
    m = _RE_MON_YYYY.match(s)
    if m:
        mon_raw, year_raw = m.group(1)[:3].lower(), m.group(2)
        if mon_raw not in MONTH_MAP:
            return None, "UNKNOWN_MONTH"
        year = int(year_raw)
        if not (1990 <= year <= 2035):
            return None, "OUT_OF_RANGE"
        return f"{year}-{MONTH_MAP[mon_raw]}", None

    # "FYxx" / "FY xxxx"
    m = _RE_FY.match(s)
    if m:
        year_raw = m.group(1)
        year = int(year_raw) if len(year_raw) == 4 else 2000 + int(year_raw)
        if not (1990 <= year <= 2035):
            return None, "OUT_OF_RANGE"
        return f"{year}-03", None  # FY label with no month -> assume Mar close

    # "Mon-YY" / "Mon YY" (2-digit year)
    m = _RE_MON_YY.match(s)
    if m:
        mon_raw, year_raw = m.group(1)[:3].lower(), m.group(2)
        if mon_raw not in MONTH_MAP:
            return None, "UNKNOWN_MONTH"
        year = 2000 + int(year_raw)
        if not (1990 <= year <= 2035):
            return None, "OUT_OF_RANGE"
        return f"{year}-{MONTH_MAP[mon_raw]}", None

    # Bare 4-digit year -> assume March FY close (Indian FY convention)
    if _RE_YEAR_ONLY.match(s):
        year = int(s)
        if not (1990 <= year <= 2035):
            return None, "OUT_OF_RANGE"
        return f"{year}-03", None

    # Anything else (e.g. "Mar 2016 9m", "Mar 2023 15", "2024.5") is an
    # interim/partial-year label or a data-entry glitch -> reject.
    return None, "PARSE_ERROR"


def normalize_ticker(raw) -> Tuple[Optional[str], Optional[str]]:
    """
    Normalise a raw company_id / ticker field: strip whitespace, upper-case,
    and enforce the NSE ticker length convention (2-12 chars). Hyphens and
    ampersands are preserved (e.g. 'BAJAJ-AUTO', 'M&M') since they are valid
    parts of real NSE tickers.

    Returns
    -------
    (normalized_value, error_reason)
        normalized_value : str, or None on failure
        error_reason      : None on success, else 'NULL_VALUE' or 'BAD_LENGTH'
    """
    if raw is None:
        return None, "NULL_VALUE"

    s = str(raw).strip()
    if s == "" or s.lower() in {"nan", "none", "missing"}:
        return None, "NULL_VALUE"

    s = s.upper()

    if not (2 <= len(s) <= 12):
        return None, "BAD_LENGTH"

    return s, None
