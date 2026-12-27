"""Slavic (3-form) and English (2-form) pluralization helpers for Intelligent UI."""

from __future__ import annotations

import math
from collections.abc import Sequence


def plural_form(value: float, forms: Sequence[str]) -> str:
    """Select the grammatically correct noun form for 2-form (EN) or 3-form (RU) tuples."""
    if len(forms) not in (2, 3):
        raise ValueError("forms must contain 2 (one, other) or 3 (one, few, many) strings")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        return forms[-1]
    fval = float(value)
    is_int = abs(fval - round(fval)) < 1e-9
    if len(forms) == 2:
        return forms[0] if (is_int and abs(round(fval)) == 1) else forms[1]
    if not is_int:
        return forms[1]
    n = abs(round(fval))
    n100 = n % 100
    n10 = n % 10
    if 11 <= n100 <= 19:
        return forms[2]
    if n10 == 1:
        return forms[0]
    if 2 <= n10 <= 4:
        return forms[1]
    return forms[2]


def format_count(value: float, forms: Sequence[str], sign: bool = False) -> str:
    """Format a number followed by its pluralized noun form."""
    is_int_val = isinstance(value, int) and not isinstance(value, bool)
    num_s = f"{value:+d}" if (sign and is_int_val) else str(value)
    return f"{num_s} {plural_form(value, forms)}"
