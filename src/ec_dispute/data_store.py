from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
from typing import Iterable


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


class OlistDataStore:
    """Read-only, indexed access to the Olist source tables."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir

        customers = _read_csv(data_dir / "olist_customers_dataset.csv")
        orders = _read_csv(data_dir / "olist_orders_dataset.csv")
        items = _read_csv(data_dir / "olist_order_items_dataset.csv")
        payments = _read_csv(data_dir / "olist_order_payments_dataset.csv")
        products = _read_csv(data_dir / "olist_products_dataset.csv")
        sellers = _read_csv(data_dir / "olist_sellers_dataset.csv")

        self.customers_by_id = {row["customer_id"]: row for row in customers}
        self.orders_by_id = {row["order_id"]: row for row in orders}
        self.products_by_id = {row["product_id"]: row for row in products}
        self.sellers_by_id = {row["seller_id"]: row for row in sellers}

        self.items_by_order = self._group(items, "order_id")
        self.payments_by_order = self._group(payments, "order_id")

        self.orders_by_customer_unique_id: dict[str, list[dict[str, str]]] = defaultdict(list)
        for order in orders:
            customer = self.customers_by_id.get(order["customer_id"])
            if customer:
                self.orders_by_customer_unique_id[customer["customer_unique_id"]].append(order)

    @staticmethod
    def _group(
        rows: Iterable[dict[str, str]], key: str
    ) -> dict[str, list[dict[str, str]]]:
        grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in rows:
            grouped[row[key]].append(row)
        return grouped

    def require_order(self, order_id: str) -> dict[str, str]:
        try:
            return self.orders_by_id[order_id]
        except KeyError as exc:
            raise ValueError(f"Order {order_id!r} does not exist in the Olist data") from exc

    def evidence_exists(self, evidence_id: str) -> bool:
        parts = evidence_id.split(":")
        kind = parts[0]
        if kind == "order" and len(parts) == 2:
            return parts[1] in self.orders_by_id
        if kind == "item" and len(parts) == 3:
            return any(
                row["order_item_id"] == parts[2]
                for row in self.items_by_order.get(parts[1], [])
            )
        if kind == "payment" and len(parts) == 3:
            return any(
                row["payment_sequential"] == parts[2]
                for row in self.payments_by_order.get(parts[1], [])
            )
        if kind == "seller" and len(parts) == 2:
            return parts[1] in self.sellers_by_id
        if kind == "policy" and len(parts) == 2:
            from .constants import ROOT_CAUSES

            return parts[1] in ROOT_CAUSES.values()
        return False
