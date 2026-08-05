from __future__ import annotations

from typing import Any

from ..constants import PRIMARY_ACTIONS, ROOT_CAUSES
from ..ollama_client import OllamaPolicyClient


class PolicyAgent:
    name = "policy_agent"

    def __init__(self, model_client: OllamaPolicyClient | None = None) -> None:
        self.model_client = model_client
        self.usage_records: list[dict[str, Any]] = []

    def run(
        self,
        order: dict[str, str],
        customer: dict[str, Any],
        order_product: dict[str, Any],
        payment: dict[str, Any],
        delivery: dict[str, Any],
    ) -> dict[str, Any]:
        status = order["order_status"]
        paid = payment["payment_total_brl"] > 0
        delivery_variance = delivery["delivery_variance_hours"]
        late_delivery = delivery_variance is not None and delivery_variance > 0
        late_sellers = delivery["late_handoff_seller_ids"]
        split_payment = payment["payment_count"] >= 2

        if status == "canceled" and paid:
            deterministic_primary = "canceled_order_paid"
        elif status == "unavailable" and paid:
            deterministic_primary = "unavailable_order_paid"
        elif late_delivery and late_sellers:
            deterministic_primary = "late_delivery_seller"
        elif late_delivery:
            deterministic_primary = "late_delivery_logistics"
        elif split_payment and payment["reconciled"] is True:
            deterministic_primary = "valid_split_payment"
        elif (
            delivery_variance is not None
            and delivery_variance <= 0
            and payment["reconciled"] is True
        ):
            deterministic_primary = "unsupported_late_claim"
        else:
            raise ValueError(
                f"No {order['order_id']} classification matches EC_POLICY_V2"
            )

        model_audit: dict[str, Any] = {
            "used": False,
            "guardrail_match": True,
        }
        primary = deterministic_primary
        if self.model_client is not None:
            facts = {
                "required_primary_issue": deterministic_primary,
                "order_status": status,
                "payment_total_brl": payment["payment_total_brl"],
                "payment_count": payment["payment_count"],
                "reconciled": payment["reconciled"],
                "delivery_variance_hours": delivery_variance,
                "late_handoff_seller_ids": late_sellers,
                "priority_rule_matches": [
                    {
                        "rank": 1,
                        "primary_issue": "canceled_order_paid",
                        "matches": status == "canceled" and paid,
                    },
                    {
                        "rank": 2,
                        "primary_issue": "unavailable_order_paid",
                        "matches": status == "unavailable" and paid,
                    },
                    {
                        "rank": 3,
                        "primary_issue": "late_delivery_seller",
                        "matches": late_delivery and bool(late_sellers),
                    },
                    {
                        "rank": 4,
                        "primary_issue": "late_delivery_logistics",
                        "matches": late_delivery and not late_sellers,
                    },
                    {
                        "rank": 5,
                        "primary_issue": "valid_split_payment",
                        "matches": split_payment and payment["reconciled"] is True,
                    },
                    {
                        "rank": 6,
                        "primary_issue": "unsupported_late_claim",
                        "matches": (
                            delivery_variance is not None
                            and delivery_variance <= 0
                            and payment["reconciled"] is True
                        ),
                    },
                ],
            }
            decision = self.model_client.classify(
                facts, required_primary_issue=deterministic_primary
            )
            primary = decision["primary_issue"]
            guardrail_match = primary == deterministic_primary
            model_audit = {
                "used": True,
                "model_id": self.model_client.model_id,
                "selected_primary_issue": primary,
                "confidence": decision["confidence"],
                "reason": decision["reason"][:500],
                "guardrail_match": guardrail_match,
                "metrics": decision["metrics"],
            }
            self.usage_records.append(model_audit)
            if not guardrail_match:
                raise ValueError(
                    "Model policy decision failed deterministic guardrail: "
                    f"model={primary}, expected={deterministic_primary}"
                )

        secondary: list[str] = []
        if order_product["item_count"] >= 2:
            secondary.append("multi_item_order")
        if order_product["seller_count"] >= 2:
            secondary.append("multi_seller_order")
        if split_payment:
            secondary.append("split_payment")
        if customer["repeat_customer"]:
            secondary.append("repeat_customer")
        if order_product["category_count"] >= 2:
            secondary.append("multiple_categories")

        if primary in {"canceled_order_paid", "unavailable_order_paid"}:
            responsible = [{"party_type": "platform", "party_id": "OLIST_PLATFORM"}]
            refund = payment["payment_total_brl"]
        elif primary == "late_delivery_seller":
            responsible = [
                {"party_type": "seller", "party_id": seller_id}
                for seller_id in late_sellers[:3]
            ]
            refund = payment["freight_total_brl"]
        elif primary == "late_delivery_logistics":
            responsible = [
                {
                    "party_type": "logistics_provider",
                    "party_id": "LOGISTICS_PROVIDER",
                }
            ]
            refund = payment["freight_total_brl"]
        else:
            responsible = []
            refund = 0.0

        actions = [PRIMARY_ACTIONS[primary]]
        if primary == "late_delivery_seller":
            actions.append("review_seller_handoff")
        elif primary == "late_delivery_logistics":
            actions.append("review_carrier_delay")
        if primary in {"canceled_order_paid", "unavailable_order_paid"}:
            actions.append("verify_refund_completion")
        if "multi_seller_order" in secondary:
            actions.append("coordinate_multi_seller_case")
        if split_payment and primary != "valid_split_payment":
            actions.append("verify_payment_allocation")

        return {
            "primary_issue": primary,
            "secondary_issues": secondary,
            "case_status": "action_required" if refund > 0 else "no_action",
            "confidence": 0.99 if order_product["item_count"] else 0.97,
            "root_cause": ROOT_CAUSES[primary],
            "responsible_parties": responsible,
            "recommended_refund_brl": refund,
            "resolution_actions": actions[:5],
            "model_audit": model_audit,
        }
