from __future__ import annotations

from collections import OrderedDict
from typing import Any, Optional

from ..utils import hours_between


class DeliveryAgent:
    name = "delivery_agent"

    def run(
        self, order: dict[str, str], items: list[dict[str, str]]
    ) -> dict[str, Any]:
        delivered_at = order.get("order_delivered_customer_date") or None
        estimated_at = order.get("order_estimated_delivery_date") or None
        carrier_at = order.get("order_delivered_carrier_date") or None

        limits_by_seller: "OrderedDict[str, str]" = OrderedDict()
        for item in items:
            seller_id = item["seller_id"]
            shipping_limit = item["shipping_limit_date"]
            current = limits_by_seller.get(seller_id)
            if current is None or shipping_limit < current:
                limits_by_seller[seller_id] = shipping_limit

        seller_analysis: list[dict[str, Any]] = []
        late_seller_ids: list[str] = []
        for seller_id, shipping_limit in limits_by_seller.items():
            variance: Optional[float] = hours_between(carrier_at, shipping_limit)
            late_handoff = variance is not None and variance > 0
            seller_analysis.append(
                {
                    "seller_id": seller_id,
                    "shipping_limit_at": shipping_limit,
                    "handoff_variance_hours": variance,
                    "late_handoff": late_handoff,
                }
            )
            if late_handoff:
                late_seller_ids.append(seller_id)

        return {
            "delivered_at": delivered_at,
            "estimated_delivery_at": estimated_at,
            "carrier_handoff_at": carrier_at,
            "delivery_variance_hours": hours_between(delivered_at, estimated_at),
            "seller_handoff_analysis": seller_analysis,
            "late_handoff_seller_ids": late_seller_ids[:3],
        }
