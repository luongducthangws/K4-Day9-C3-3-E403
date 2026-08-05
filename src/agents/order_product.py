from __future__ import annotations

from dataclasses import dataclass

from src.contracts.models import OrderProductFinding
from src.data.repository import OlistRepository


def stable_unique(values: list[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(values))


@dataclass(frozen=True, slots=True)
class OrderProductAgent:
    repository: OlistRepository

    def investigate(self, order_id: str) -> OrderProductFinding:
        order = self.repository.order(order_id)
        if order.is_empty():
            raise LookupError(f"order not found: {order_id}")
        items = self.repository.order_products(order_id)
        item_ids = tuple(f"{order_id}:{value}" for value in items["order_item_id"].head(5))
        seller_ids = stable_unique([str(value) for value in items["seller_id"]])
        product_ids = stable_unique([str(value) for value in items["product_id"]])
        categories = stable_unique(
            [str(value) for value in items["product_category_name"].drop_nulls()]
        )
        return OrderProductFinding(
            order_id=order_id,
            status=str(order.item(0, "order_status")),
            item_ids=item_ids,
            seller_ids=seller_ids[:3],
            product_ids=product_ids[:5],
            category_names=categories[:5],
            item_count=items.height,
            seller_count=len(seller_ids),
            category_count=len(categories),
        )
