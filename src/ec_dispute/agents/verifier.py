from __future__ import annotations

import math
from datetime import datetime
from decimal import Decimal
from typing import Any

from ..constants import ARRAY_LIMITS, PRIMARY_ACTIONS, PRIMARY_ISSUES, ROOT_CAUSES
from ..data_store import OlistDataStore
from ..schema_validation import OutputSchemaValidator
from ..utils import money

SECONDARY_ORDER = [
    "multi_item_order",
    "multi_seller_order",
    "split_payment",
    "repeat_customer",
    "multiple_categories",
]


class VerifierAgent:
    name = "verifier_agent"

    def __init__(self, store: OlistDataStore) -> None:
        self.store = store
        self.schema_validator = OutputSchemaValidator()

    def run(self, output: dict[str, Any]) -> dict[str, Any]:
        errors = self.schema_validator.validate(output)
        if errors:
            raise ValueError("; ".join(errors))

        assessment = output.get("case_assessment", {})
        primary = assessment.get("primary_issue")

        if primary not in PRIMARY_ISSUES:
            errors.append(f"invalid primary issue: {primary!r}")
        if assessment.get("case_status") not in {"action_required", "no_action"}:
            errors.append("invalid case_status")
        confidence = assessment.get("confidence")
        if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
            errors.append("confidence must be in [0, 1]")

        self._check_limits(output, errors)
        self._check_timestamps(output, errors)
        self._check_finite_numbers(output, "$", errors)

        evidence_ids = output.get("evidence_ids", [])
        for evidence_id in evidence_ids:
            if not self.store.evidence_exists(evidence_id):
                errors.append(f"false or malformed evidence: {evidence_id}")
        if len(evidence_ids) != len(set(evidence_ids)):
            errors.append("evidence_ids contains duplicates")

        root_causes = output.get("root_cause_analysis", {}).get("ranked_causes", [])
        expected_cause = ROOT_CAUSES.get(primary)
        if root_causes != [{"cause_code": expected_cause, "rank": 1}]:
            errors.append("root cause does not match primary issue")

        self._check_secondary_order(output, errors)
        self._check_actions(output, errors)
        self._check_entity_references(output, errors)
        self._check_payment_arithmetic(output, errors)
        self._check_delivery_consistency(output, errors)
        self._check_evidence_contract(output, errors)
        self._check_resolution_contract(output, errors)

        payment = output.get("payment_reconciliation", {})
        if not output.get("affected_entities", {}).get("item_ids"):
            for field in ("item_total_brl", "freight_total_brl", "expected_total_brl", "difference_brl", "reconciled"):
                if payment.get(field) is not None:
                    errors.append(f"{field} must be null when the order has no items")

        refund = output.get("financial_resolution", {}).get("recommended_refund_brl")
        expected_status = "action_required" if isinstance(refund, (int, float)) and refund > 0 else "no_action"
        if assessment.get("case_status") != expected_status:
            errors.append("case_status does not agree with recommended refund")

        if errors:
            raise ValueError("; ".join(errors))
        return {"valid": True, "error_count": 0}

    @staticmethod
    def _check_secondary_order(output: dict[str, Any], errors: list[str]) -> None:
        secondary = output["case_assessment"]["secondary_issues"]
        expected = sorted(secondary, key=SECONDARY_ORDER.index)
        if secondary != expected:
            errors.append("secondary_issues violates EC_POLICY_V2 ordering")

    @staticmethod
    def _check_actions(output: dict[str, Any], errors: list[str]) -> None:
        assessment = output["case_assessment"]
        primary = assessment["primary_issue"]
        secondary = assessment["secondary_issues"]
        split_payment = "split_payment" in secondary
        expected = [PRIMARY_ACTIONS[primary]]
        if primary == "late_delivery_seller":
            expected.append("review_seller_handoff")
        elif primary == "late_delivery_logistics":
            expected.append("review_carrier_delay")
        if primary in {"canceled_order_paid", "unavailable_order_paid"}:
            expected.append("verify_refund_completion")
        if "multi_seller_order" in secondary:
            expected.append("coordinate_multi_seller_case")
        if split_payment and primary != "valid_split_payment":
            expected.append("verify_payment_allocation")
        if output["resolution_actions"] != expected[:5]:
            errors.append("resolution_actions does not match required policy order")

    def _check_entity_references(
        self, output: dict[str, Any], errors: list[str]
    ) -> None:
        entities = output["affected_entities"]
        order_id = entities["order_ids"][0]
        if order_id not in self.store.orders_by_id:
            errors.append(f"affected order does not exist: {order_id}")
        for item_id in entities["item_ids"]:
            item_order_id, item_sequence = item_id.split(":", 1)
            if item_order_id != order_id or not any(
                row["order_item_id"] == item_sequence
                for row in self.store.items_by_order.get(order_id, [])
            ):
                errors.append(f"affected item is not part of order: {item_id}")
        for payment_id in entities["payment_ids"]:
            payment_order_id, payment_sequence = payment_id.split(":", 1)
            if payment_order_id != order_id or not any(
                row["payment_sequential"] == payment_sequence
                for row in self.store.payments_by_order.get(order_id, [])
            ):
                errors.append(f"affected payment is not part of order: {payment_id}")
        for seller_id in entities["seller_ids"]:
            if seller_id not in self.store.sellers_by_id:
                errors.append(f"affected seller does not exist: {seller_id}")
        for related_order_id in output["customer_context"]["related_order_ids"]:
            if related_order_id not in self.store.orders_by_id or related_order_id == order_id:
                errors.append(f"invalid related order: {related_order_id}")
        for product_id in output["product_context"]["product_ids"]:
            if product_id not in self.store.products_by_id:
                errors.append(f"product does not exist: {product_id}")

    @staticmethod
    def _check_payment_arithmetic(
        output: dict[str, Any], errors: list[str]
    ) -> None:
        payment = output["payment_reconciliation"]
        item_total = payment["item_total_brl"]
        freight_total = payment["freight_total_brl"]
        if item_total is None or freight_total is None:
            return
        expected_total = money(Decimal(str(item_total)) + Decimal(str(freight_total)))
        difference = money(
            Decimal(str(payment["payment_total_brl"])) - Decimal(str(expected_total))
        )
        reconciled = abs(Decimal(str(difference))) <= Decimal("0.10")
        if payment["expected_total_brl"] != expected_total:
            errors.append("expected_total_brl does not equal item + freight")
        if payment["difference_brl"] != difference:
            errors.append("difference_brl does not equal payment - expected total")
        if payment["reconciled"] is not reconciled:
            errors.append("reconciled does not match the 0.10 BRL tolerance")

    @staticmethod
    def _check_delivery_consistency(
        output: dict[str, Any], errors: list[str]
    ) -> None:
        delivery = output["delivery_analysis"]
        analysis = delivery["seller_handoff_analysis"]
        late_ids = [row["seller_id"] for row in analysis if row["late_handoff"]]
        if delivery["late_handoff_seller_ids"] != late_ids:
            errors.append("late_handoff_seller_ids does not match seller analysis")
        for row in analysis:
            variance = row["handoff_variance_hours"]
            expected_late = variance is not None and variance > 0
            if row["late_handoff"] is not expected_late:
                errors.append(
                    f"late_handoff does not match variance for seller {row['seller_id']}"
                )

    @staticmethod
    def _check_evidence_contract(
        output: dict[str, Any], errors: list[str]
    ) -> None:
        entities = output["affected_entities"]
        cause = output["root_cause_analysis"]["ranked_causes"][0]["cause_code"]
        responsible_sellers = [
            row["party_id"]
            for row in output["root_cause_analysis"]["responsible_parties"]
            if row["party_type"] == "seller"
        ]
        expected = [f"order:{order_id}" for order_id in entities["order_ids"]]
        expected.extend(f"item:{item_id}" for item_id in entities["item_ids"])
        expected.extend(f"payment:{payment_id}" for payment_id in entities["payment_ids"])
        expected.extend(f"seller:{seller_id}" for seller_id in responsible_sellers)
        expected.append(f"policy:{cause}")
        if output["evidence_ids"] != expected[:20]:
            errors.append("evidence_ids does not match affected entities and policy")

    @staticmethod
    def _check_resolution_contract(
        output: dict[str, Any], errors: list[str]
    ) -> None:
        primary = output["case_assessment"]["primary_issue"]
        payment = output["payment_reconciliation"]
        parties = output["root_cause_analysis"]["responsible_parties"]
        late_sellers = output["delivery_analysis"]["late_handoff_seller_ids"]
        if primary in {"canceled_order_paid", "unavailable_order_paid"}:
            expected_parties = [
                {"party_type": "platform", "party_id": "OLIST_PLATFORM"}
            ]
            expected_refund = payment["payment_total_brl"]
        elif primary == "late_delivery_seller":
            expected_parties = [
                {"party_type": "seller", "party_id": seller_id}
                for seller_id in late_sellers
            ]
            expected_refund = payment["freight_total_brl"]
        elif primary == "late_delivery_logistics":
            expected_parties = [
                {
                    "party_type": "logistics_provider",
                    "party_id": "LOGISTICS_PROVIDER",
                }
            ]
            expected_refund = payment["freight_total_brl"]
        else:
            expected_parties = []
            expected_refund = 0.0
        if parties != expected_parties:
            errors.append("responsible_parties does not match primary issue")
        if output["financial_resolution"]["recommended_refund_brl"] != expected_refund:
            errors.append("recommended_refund_brl does not match primary issue")

    @staticmethod
    def _check_limits(output: dict[str, Any], errors: list[str]) -> None:
        containers = {
            "order_ids": output.get("affected_entities", {}).get("order_ids", []),
            "item_ids": output.get("affected_entities", {}).get("item_ids", []),
            "seller_ids": output.get("affected_entities", {}).get("seller_ids", []),
            "payment_ids": output.get("affected_entities", {}).get("payment_ids", []),
            "related_order_ids": output.get("customer_context", {}).get("related_order_ids", []),
            "product_ids": output.get("product_context", {}).get("product_ids", []),
            "category_names": output.get("product_context", {}).get("category_names", []),
            "ranked_causes": output.get("root_cause_analysis", {}).get("ranked_causes", []),
            "responsible_parties": output.get("root_cause_analysis", {}).get("responsible_parties", []),
            "evidence_ids": output.get("evidence_ids", []),
            "resolution_actions": output.get("resolution_actions", []),
        }
        for name, values in containers.items():
            if not isinstance(values, list):
                errors.append(f"{name} must be an array")
            elif len(values) > ARRAY_LIMITS[name]:
                errors.append(f"{name} exceeds its limit")

    @staticmethod
    def _check_timestamps(output: dict[str, Any], errors: list[str]) -> None:
        delivery = output.get("delivery_analysis", {})
        values = [
            delivery.get("delivered_at"),
            delivery.get("estimated_delivery_at"),
            delivery.get("carrier_handoff_at"),
        ]
        values.extend(
            row.get("shipping_limit_at")
            for row in delivery.get("seller_handoff_analysis", [])
        )
        for value in values:
            if value is None:
                continue
            try:
                datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
            except (TypeError, ValueError):
                errors.append(f"invalid timestamp: {value!r}")

    @classmethod
    def _check_finite_numbers(
        cls, value: Any, path: str, errors: list[str]
    ) -> None:
        if isinstance(value, float) and not math.isfinite(value):
            errors.append(f"non-finite number at {path}")
        elif isinstance(value, dict):
            for key, child in value.items():
                cls._check_finite_numbers(child, f"{path}.{key}", errors)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                cls._check_finite_numbers(child, f"{path}[{index}]", errors)
