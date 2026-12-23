"""Exact conversion between a human decimal amount and a token's base units."""

from __future__ import annotations

import re


def to_base_units(human: str, decimals: int) -> str:
    """Convert ``"1.50"`` to ``"1500000"`` for a 6-decimal token.

    Raises ValueError on a malformed amount, on negative decimals, and on more fractional
    digits than the token has: truncating them would send a different amount than the caller
    wrote.
    """
    if isinstance(decimals, bool) or not isinstance(decimals, int) or decimals < 0:
        raise ValueError(f"invalid decimals: {decimals}")
    text = human.strip()
    if not re.fullmatch(r"[0-9]+(\.[0-9]+)?", text):
        raise ValueError(f"invalid amount: {human}")
    whole, _, frac = text.partition(".")
    if len(frac) > decimals:
        raise ValueError(
            f"amount {human} has {len(frac)} decimal places, but this token has {decimals}"
        )
    return (whole + frac.ljust(decimals, "0")).lstrip("0") or "0"


def format_amount(base: str, decimals: int) -> str:
    """Convert ``"1500000"`` to ``"1.5"`` for a 6-decimal token.

    Trailing zeros are dropped. Anything but a non-negative integer string is returned as is.
    """
    text = base.strip()
    if not re.fullmatch(r"[0-9]+", text):
        return base
    if decimals <= 0:
        return text
    padded = text.rjust(decimals + 1, "0")
    whole, frac = padded[:-decimals], padded[-decimals:].rstrip("0")
    return f"{whole}.{frac}" if frac else whole
