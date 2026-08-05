from __future__ import annotations

from dataclasses import dataclass

from src.agents.customer import CustomerAgent
from src.agents.delivery import DeliveryAgent
from src.agents.google_advisory import GroqAdvisoryAgent
from src.agents.order_product import OrderProductAgent
from src.agents.payment import PaymentAgent
from src.agents.policy import PolicyAgent
from src.agents.verifier import VerifierAgent
from src.contracts.models import (
    AffectedEntities,
    CaseAssessment,
    CaseInput,
    CaseOutput,
    CustomerContext,
    DeliveryAnalysis,
    FinancialResolution,
    PaymentReconciliation,
    ProductContext,
    RootCauseAnalysis,
)
from src.runtime.trace import TraceWriter


@dataclass(frozen=True, slots=True)
class Coordinator:
    customer_agent: CustomerAgent
    order_agent: OrderProductAgent
    payment_agent: PaymentAgent
    delivery_agent: DeliveryAgent
    policy_agent: PolicyAgent
    verifier_agent: VerifierAgent
    advisory_agent: GroqAdvisoryAgent
    trace: TraceWriter

    async def process(self, case: CaseInput) -> CaseOutput:
        order_id = case.customer_request.claimed_order_id
        self.trace.event(case.case_id, "coordinator", "case_started", {"order_id": order_id})
        customer = self.customer_agent.investigate(order_id)
        self.trace.event(case.case_id, "customer_agent", "handoff_completed", customer.model_dump())
        order = self.order_agent.investigate(order_id)
        self.trace.event(case.case_id, "order_product_agent", "handoff_completed", order.model_dump())
        payment = self.payment_agent.investigate(order_id)
        self.trace.event(case.case_id, "payment_agent", "handoff_completed", payment.model_dump())
        delivery = self.delivery_agent.investigate(order_id)
        self.trace.event(case.case_id, "delivery_agent", "handoff_completed", delivery.model_dump())
        decision = self.policy_agent.decide(customer, order, payment, delivery)
        self.trace.event(case.case_id, "policy_agent", "decision_completed", decision.model_dump())
        causes = tuple(item.cause_code for item in decision.ranked_causes)
        evidence = (
            (f"order:{order_id}",)
            + tuple(f"item:{value}" for value in order.item_ids)
            + tuple(f"payment:{value}" for value in payment.payment_ids)
            + tuple(
                f"seller:{party.party_id}"
                for party in decision.responsible_parties
                if party.party_type == "seller"
            )
            + tuple(f"policy:{value}" for value in causes)
        )[:20]
        result = CaseOutput(
            case_id=case.case_id,
            case_assessment=CaseAssessment(
                primary_issue=decision.primary_issue,
                secondary_issues=decision.secondary_issues,
                case_status=decision.case_status,
                confidence=decision.confidence,
            ),
            affected_entities=AffectedEntities(
                order_ids=(order_id,),
                item_ids=order.item_ids,
                seller_ids=order.seller_ids,
                payment_ids=payment.payment_ids,
            ),
            customer_context=CustomerContext(**customer.model_dump()),
            product_context=ProductContext(
                product_ids=order.product_ids,
                category_names=order.category_names,
            ),
            delivery_analysis=DeliveryAnalysis(**delivery.model_dump()),
            payment_reconciliation=PaymentReconciliation(
                **payment.model_dump(exclude={"payment_ids", "payment_count"})
            ),
            root_cause_analysis=RootCauseAnalysis(
                ranked_causes=decision.ranked_causes,
                responsible_parties=decision.responsible_parties,
            ),
            evidence_ids=evidence,
            financial_resolution=FinancialResolution(
                recommended_refund_brl=decision.recommended_refund_brl
            ),
            resolution_actions=decision.resolution_actions,
        )
        self.verifier_agent.verify(result)
        self.trace.event(case.case_id, "verifier_agent", "verification_completed", {"valid": True})
        advisory = await self.advisory_agent.review(result)
        if advisory is not None:
            self.trace.event(case.case_id, "groq_advisory_agent", "review_completed", advisory.model_dump())
        return result
