from __future__ import annotations

from dataclasses import dataclass

from src.contracts.models import PaymentFinding
from src.data.repository import OlistRepository


@dataclass(frozen=True, slots=True)
class PaymentAgent:
    repository: OlistRepository

    def investigate(self, order_id: str) -> PaymentFinding:
        items = self.repository.order_items(order_id)
        payments = self.repository.order_payments(order_id)
        item_total = round(float(items["price"].sum() or 0), 2)
        freight_total = round(float(items["freight_value"].sum() or 0), 2)
        payment_total = round(float(payments["payment_value"].sum() or 0), 2)
        has_items = not items.is_empty()
        expected = round(item_total + freight_total, 2) if has_items else None
        difference = round(payment_total - expected, 2) if expected is not None else None
        reconciled = abs(difference) <= 0.10 if difference is not None else None
        payment_ids = tuple(
            f"{order_id}:{value}" for value in payments["payment_sequential"].head(5)
        )
        payment_types = tuple(dict.fromkeys(str(value) for value in payments["payment_type"]))
        return PaymentFinding(
            payment_ids=payment_ids,
            item_total_brl=item_total,
            freight_total_brl=freight_total,
            expected_total_brl=expected,
            payment_total_brl=payment_total,
            difference_brl=difference,
            reconciled=reconciled,
            payment_types=payment_types,
            payment_count=payments.height,
        )
