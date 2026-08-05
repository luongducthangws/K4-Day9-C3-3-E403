from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from src.contracts.models import DeliveryFinding, SellerHandoff
from src.data.repository import OlistRepository


CSV_TIME = "%Y-%m-%d %H:%M:%S"


def hours_between(later: str | None, earlier: str | None) -> float | None:
    if later is None or earlier is None:
        return None
    delta = datetime.strptime(later, CSV_TIME) - datetime.strptime(earlier, CSV_TIME)
    return round(delta.total_seconds() / 3600, 2)


@dataclass(frozen=True, slots=True)
class DeliveryAgent:
    repository: OlistRepository

    def investigate(self, order_id: str) -> DeliveryFinding:
        order = self.repository.order(order_id)
        items = self.repository.order_items(order_id)
        delivered = self._text(order, "order_delivered_customer_date")
        estimated = self._text(order, "order_estimated_delivery_date")
        carrier = self._text(order, "order_delivered_carrier_date")
        analysis: list[SellerHandoff] = []
        if carrier is not None:
            for seller_id in dict.fromkeys(str(value) for value in items["seller_id"]):
                seller_items = items.filter(items["seller_id"] == seller_id)
                limit_value = seller_items["shipping_limit_date"].min()
                if limit_value is None:
                    continue
                limit = str(limit_value)
                variance = hours_between(carrier, limit)
                analysis.append(
                    SellerHandoff(
                        seller_id=seller_id,
                        shipping_limit_at=limit,
                        handoff_variance_hours=variance,
                        late_handoff=variance is not None and variance > 0,
                    )
                )
        late_ids = tuple(item.seller_id for item in analysis if item.late_handoff)
        return DeliveryFinding(
            delivered_at=delivered,
            estimated_delivery_at=estimated,
            carrier_handoff_at=carrier,
            delivery_variance_hours=hours_between(delivered, estimated),
            seller_handoff_analysis=tuple(analysis),
            late_handoff_seller_ids=late_ids,
        )

    @staticmethod
    def _text(frame, column: str) -> str | None:
        value = frame.item(0, column)
        return None if value is None else str(value)
