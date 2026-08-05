from __future__ import annotations

from typing import Any

from ..data_store import OlistDataStore
from ..utils import stable_unique


class OrderProductAgent:
    name = "order_product_agent"

    def __init__(self, store: OlistDataStore) -> None:
        self.store = store

    def run(self, order: dict[str, str]) -> dict[str, Any]:
        order_id = order["order_id"]
        items = self.store.items_by_order.get(order_id, [])
        item_ids = [f"{order_id}:{row['order_item_id']}" for row in items]
        seller_ids = stable_unique(row["seller_id"] for row in items)
        product_ids = stable_unique(row["product_id"] for row in items)

        for seller_id in seller_ids:
            if seller_id not in self.store.sellers_by_id:
                raise ValueError(f"Seller {seller_id!r} is missing")

        categories: list[str] = []
        for product_id in product_ids:
            product = self.store.products_by_id.get(product_id)
            if product is None:
                raise ValueError(f"Product {product_id!r} is missing")
            category = product.get("product_category_name", "")
            if category and category not in categories:
                categories.append(category)

        return {
            "items": items,
            "item_ids": item_ids[:5],
            "all_seller_ids": seller_ids,
            "seller_ids": seller_ids[:3],
            "product_ids": product_ids[:5],
            "category_names": categories[:5],
            "item_count": len(items),
            "seller_count": len(seller_ids),
            "category_count": len(categories),
        }
