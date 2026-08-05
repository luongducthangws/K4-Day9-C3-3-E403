from __future__ import annotations

from dataclasses import dataclass

from src.contracts.models import CustomerFinding
from src.data.repository import OlistRepository


@dataclass(frozen=True, slots=True)
class CustomerAgent:
    repository: OlistRepository

    def investigate(self, order_id: str) -> CustomerFinding:
        customer = self.repository.customer_for_order(order_id)
        if customer.is_empty():
            raise LookupError(f"customer not found for order {order_id}")
        unique_id = str(customer.item(0, "customer_unique_id"))
        related = self.repository.related_orders(unique_id, order_id)
        return CustomerFinding(
            customer_unique_id=unique_id,
            related_order_ids=tuple(str(value) for value in related["order_id"].head(5)),
        )
