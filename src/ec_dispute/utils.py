from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, TypeVar

T = TypeVar("T")
TWOPLACES = Decimal("0.01")


def stable_unique(values: Iterable[T]) -> list[T]:
    seen: set[T] = set()
    result: list[T] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


def decimal_value(value: str | int | float | Decimal) -> Decimal:
    return Decimal(str(value))


def money(value: Decimal) -> float:
    return float(value.quantize(TWOPLACES, rounding=ROUND_HALF_UP))


def hours_between(later: str | None, earlier: str | None) -> float | None:
    if not later or not earlier:
        return None
    delta = datetime.fromisoformat(later) - datetime.fromisoformat(earlier)
    value = Decimal(str(delta.total_seconds())) / Decimal("3600")
    return money(value)
