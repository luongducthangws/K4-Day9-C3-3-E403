from __future__ import annotations

import math
from datetime import datetime
from typing import Any

from ..constants import ARRAY_LIMITS, PRIMARY_ACTIONS, PRIMARY_ISSUES, ROOT_CAUSES
from ..data_store import OlistDataStore


class VerifierAgent:
    name = "verifier_agent"

    def __init__(self, store: OlistDataStore) -> None:
        self.store = store

    def run(self, output: dict[str, Any]) -> dict[str, Any]:
        errors: list[str] = []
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

        actions = output.get("resolution_actions", [])
        if primary in PRIMARY_ACTIONS and (not actions or actions[0] != PRIMARY_ACTIONS[primary]):
            errors.append("primary resolution action is missing or out of order")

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
