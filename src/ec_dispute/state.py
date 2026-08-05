from __future__ import annotations

from typing import Any, TypedDict


class InvestigationState(TypedDict, total=False):
    case: dict[str, Any]
    order: dict[str, str]
    customer_result: dict[str, Any]
    order_product_result: dict[str, Any]
    payment_result: dict[str, Any]
    delivery_result: dict[str, Any]
    policy_result: dict[str, Any]
    output: dict[str, Any]
    verification: dict[str, Any]
