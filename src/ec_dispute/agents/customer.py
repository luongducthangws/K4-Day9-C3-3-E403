from __future__ import annotations

from typing import Any

from ..data_store import OlistDataStore


class CustomerAgent:
    name = "customer_agent"

    def __init__(self, store: OlistDataStore) -> None:
        self.store = store

    def run(self, order: dict[str, str]) -> dict[str, Any]:
        customer = self.store.customers_by_id.get(order["customer_id"])
        if customer is None:
            raise ValueError(f"Customer {order['customer_id']!r} is missing")

        unique_id = customer["customer_unique_id"]
        related_order_ids = [
            row["order_id"]
            for row in self.store.orders_by_customer_unique_id.get(unique_id, [])
            if row["order_id"] != order["order_id"]
        ][:5]

        return {
            "customer_unique_id": unique_id,
            "related_order_ids": related_order_ids,
            "repeat_customer": bool(related_order_ids),
        }
