from __future__ import annotations

from dataclasses import dataclass

from src.contracts.models import (
    CustomerFinding,
    DeliveryFinding,
    OrderProductFinding,
    PaymentFinding,
    ResolutionAction,
    SecondaryIssue,
    PolicyDecision,
    RankedCause,
    ResponsibleParty,
)


@dataclass(frozen=True, slots=True)
class PolicyAgent:
    def decide(
        self,
        customer: CustomerFinding,
        order: OrderProductFinding,
        payment: PaymentFinding,
        delivery: DeliveryFinding,
    ) -> PolicyDecision:
        secondary: list[SecondaryIssue] = []
        if order.item_count >= 2:
            secondary.append("multi_item_order")
        if order.seller_count >= 2:
            secondary.append("multi_seller_order")
        if payment.payment_count >= 2:
            secondary.append("split_payment")
        if customer.related_order_ids:
            secondary.append("repeat_customer")
        if order.category_count >= 2:
            secondary.append("multiple_categories")

        late_delivery = (
            delivery.delivery_variance_hours is not None
            and delivery.delivery_variance_hours > 0
        )
        actions: list[ResolutionAction]
        parties: tuple[ResponsibleParty, ...]
        if order.status == "canceled" and payment.payment_total_brl > 0:
            issue, cause, refund = "canceled_order_paid", "ORDER_CANCELED_AFTER_PAYMENT", payment.payment_total_brl
            parties = (ResponsibleParty(party_type="platform", party_id="OLIST_PLATFORM"),)
            actions = ["issue_full_refund", "verify_refund_completion"]
        elif order.status == "unavailable" and payment.payment_total_brl > 0:
            issue, cause, refund = "unavailable_order_paid", "ORDER_UNAVAILABLE_AFTER_PAYMENT", payment.payment_total_brl
            parties = (ResponsibleParty(party_type="platform", party_id="OLIST_PLATFORM"),)
            actions = ["issue_full_refund", "verify_refund_completion"]
        elif late_delivery and delivery.late_handoff_seller_ids:
            issue, cause, refund = "late_delivery_seller", "SELLER_HANDOFF_AFTER_LIMIT", payment.freight_total_brl
            parties = tuple(ResponsibleParty(party_type="seller", party_id=value) for value in delivery.late_handoff_seller_ids[:3])
            actions = ["refund_freight", "review_seller_handoff"]
        elif late_delivery:
            issue, cause, refund = "late_delivery_logistics", "CARRIER_DELIVERED_AFTER_ESTIMATE", payment.freight_total_brl
            parties = (ResponsibleParty(party_type="logistics_provider", party_id="LOGISTICS_PROVIDER"),)
            actions = ["refund_freight", "review_carrier_delay"]
        elif payment.payment_count >= 2 and payment.reconciled is True:
            issue, cause, refund = "valid_split_payment", "MULTIPLE_PAYMENTS_RECONCILED", 0.0
            parties, actions = (), ["explain_valid_split_payment"]
        else:
            issue, cause, refund = "unsupported_late_claim", "DELIVERY_WITHIN_ESTIMATE", 0.0
            parties, actions = (), ["reject_late_refund"]

        if order.seller_count >= 2:
            actions.append("coordinate_multi_seller_case")
        if payment.payment_count >= 2 and issue != "valid_split_payment":
            actions.append("verify_payment_allocation")
        refund = round(refund, 2)
        return PolicyDecision(
            primary_issue=issue,
            secondary_issues=tuple(secondary),
            case_status="action_required" if refund > 0 else "no_action",
            confidence=0.95,
            ranked_causes=(RankedCause(cause_code=cause, rank=1),),
            responsible_parties=parties,
            recommended_refund_brl=refund,
            resolution_actions=tuple(actions[:5]),
        )
