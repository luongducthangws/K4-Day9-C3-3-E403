from __future__ import annotations

from dataclasses import dataclass

from src.contracts.models import CaseOutput
from src.data.repository import OlistRepository


@dataclass(frozen=True, slots=True)
class VerifierAgent:
    repository: OlistRepository

    def verify(self, result: CaseOutput) -> None:
        if self.repository.order(result.affected_entities.order_ids[0]).is_empty():
            raise ValueError("output references an unknown order")
        limits = (
            (result.affected_entities.order_ids, 5),
            (result.affected_entities.item_ids, 5),
            (result.affected_entities.seller_ids, 3),
            (result.affected_entities.payment_ids, 5),
            (result.customer_context.related_order_ids, 5),
            (result.product_context.product_ids, 5),
            (result.product_context.category_names, 5),
            (result.root_cause_analysis.ranked_causes, 3),
            (result.root_cause_analysis.responsible_parties, 3),
            (result.evidence_ids, 20),
            (result.resolution_actions, 5),
        )
        if any(len(values) > maximum for values, maximum in limits):
            raise ValueError("output exceeds schema array limits")
        expected_status = (
            "action_required"
            if result.financial_resolution.recommended_refund_brl > 0
            else "no_action"
        )
        if result.case_assessment.case_status != expected_status:
            raise ValueError("case status does not match refund")
