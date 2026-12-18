"""Decimal money helpers.

Every monetary value in AVENIQ is a Decimal quantised to two places with
ROUND_HALF_UP. Never use float for money.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def money(value: Decimal | int | str) -> Decimal:
    """Quantise any numeric input to a two-decimal money value."""
    try:
        return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError) as exc:  # pragma: no cover - defensive
        raise ValueError(f"Invalid monetary value: {value!r}") from exc


def as_decimal(value: Decimal | int | str | None) -> Decimal:
    """Convert a DB aggregate result (Decimal, int or None) to Decimal."""
    if value is None:
        return ZERO
    return money(value)
