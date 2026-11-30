"""Money helpers. Decimal only, never float (blueprint section 11.1).

Rounding happens only at output boundaries:
- generic money: ROUND_HALF_EVEN to 2 dp
- EMI display: ROUND_HALF_UP to 2 dp
"""
from __future__ import annotations

from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, localcontext

PREC = 34
ZERO = Decimal("0")
ONE = Decimal("1")
PAISA = Decimal("0.01")
EPS = Decimal("0.005")  # below half a paisa counts as zero


def D(value) -> Decimal:
    """Convert a str/int/Decimal into Decimal. Floats are rejected on purpose."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise TypeError("bool is not money")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str):
        return Decimal(value.strip().replace(",", ""))
    if value is None:
        return ZERO
    raise TypeError(f"Money must be str, int or Decimal, not {type(value).__name__}")


def money(value: Decimal) -> str:
    """Generic money output: HALF_EVEN to 2 dp, as a string."""
    return str(D(value).quantize(PAISA, rounding=ROUND_HALF_EVEN))


def round_half_even(value: Decimal, places: int = 2) -> Decimal:
    return D(value).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN)


def round_half_up(value: Decimal, places: int = 2) -> Decimal:
    return D(value).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def with_precision(fn):
    """Decorator: run fn under a fixed high-precision Decimal context, so results
    do not depend on the caller's context."""

    def wrapper(*args, **kwargs):
        with localcontext() as c:
            c.prec = PREC
            c.rounding = ROUND_HALF_EVEN
            return fn(*args, **kwargs)

    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    wrapper.__wrapped__ = fn
    return wrapper
