"""Plain-English number formatting and phrasing helpers."""
from __future__ import annotations

import math


def num(x, digits=0) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    ax = abs(x)
    if ax >= 1e9:
        return f"{x / 1e9:,.1f} billion"
    if ax >= 1e6:
        return f"{x / 1e6:,.1f} million"
    if digits == 0 and ax < 10 and x != int(x):
        return f"{x:,.2f}"
    return f"{x:,.{digits}f}"


def pct(x, digits=0) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    v = x * 100
    if digits == 0 and 0 < abs(v) < 1:
        digits = 1
    return f"{v:.{digits}f}%"


def pts(x) -> str:
    """Difference between two percentages, in percentage points."""
    return f"{abs(x) * 100:.1f} percentage points"


def p_value_words(p: float) -> str:
    if p < 0.001:
        return "less than 1 time in 1,000"
    if p < 0.01:
        return f"about 1 time in {round(1 / p):,}"
    if p < 0.5:
        return f"about {round(p * 100)} times in 100"
    return "very often"


def verdict(p: float) -> str:
    if p < 0.01:
        return "is very likely real"
    if p < 0.05:
        return "is probably real"
    if p < 0.10:
        return "is not clear yet: it could be luck"
    return "could easily be luck"


def strength(r: float) -> str:
    a = abs(r)
    if a >= 0.7:
        return "strongly"
    if a >= 0.4:
        return "moderately"
    if a >= 0.2:
        return "weakly"
    return "barely"


def join(items: list[str]) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]
