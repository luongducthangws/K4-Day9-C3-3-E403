from __future__ import annotations

from decimal import Decimal
from typing import Any

from ..data_store import OlistDataStore
from ..utils import decimal_value, money, stable_unique


class PaymentAgent:
    name = "payment_agent"

    def __init__(self, store: OlistDataStore) -> None:
        self.store = store

    def run(
        self, order: dict[str, str], items: list[dict[str, str]]
    ) -> dict[str, Any]:
        order_id = order["order_id"]
        payment_rows = self.store.payments_by_order.get(order_id, [])
        payment_total = sum(
            (decimal_value(row["payment_value"]) for row in payment_rows), Decimal("0")
        )

        payment_ids = [
            f"{order_id}:{row['payment_sequential']}" for row in payment_rows
        ][:5]
        payment_types = stable_unique(row["payment_type"] for row in payment_rows)

        if not items:
            return {
                "payment_rows": payment_rows,
                "payment_ids": payment_ids,
                "payment_count": len(payment_rows),
                "currency": "BRL",
                "item_total_brl": None,
                "freight_total_brl": None,
                "expected_total_brl": None,
                "payment_total_brl": money(payment_total),
                "difference_brl": None,
                "reconciled": None,
                "payment_types": payment_types,
            }

        item_total = sum(
            (decimal_value(row["price"]) for row in items), Decimal("0")
        )
        freight_total = sum(
            (decimal_value(row["freight_value"]) for row in items), Decimal("0")
        )
        expected_total = item_total + freight_total
        difference = payment_total - expected_total

        return {
            "payment_rows": payment_rows,
            "payment_ids": payment_ids,
            "payment_count": len(payment_rows),
            "currency": "BRL",
            "item_total_brl": money(item_total),
            "freight_total_brl": money(freight_total),
            "expected_total_brl": money(expected_total),
            "payment_total_brl": money(payment_total),
            "difference_brl": money(difference),
            "reconciled": abs(difference) <= Decimal("0.10"),
            "payment_types": payment_types,
        }
