from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

CaseId = Annotated[str, Field(pattern=r"^EC_\d{3}$")]
Timestamp = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")]
PrimaryIssue = Literal[
    "canceled_order_paid",
    "unavailable_order_paid",
    "late_delivery_seller",
    "late_delivery_logistics",
    "valid_split_payment",
    "unsupported_late_claim",
]
SecondaryIssue = Literal[
    "multi_item_order",
    "multi_seller_order",
    "split_payment",
    "repeat_customer",
    "multiple_categories",
]
CauseCode = Literal[
    "SELLER_HANDOFF_AFTER_LIMIT",
    "CARRIER_DELIVERED_AFTER_ESTIMATE",
    "ORDER_CANCELED_AFTER_PAYMENT",
    "ORDER_UNAVAILABLE_AFTER_PAYMENT",
    "MULTIPLE_PAYMENTS_RECONCILED",
    "DELIVERY_WITHIN_ESTIMATE",
]
ResolutionAction = Literal[
    "issue_full_refund",
    "refund_freight",
    "explain_valid_split_payment",
    "reject_late_refund",
    "review_seller_handoff",
    "review_carrier_delay",
    "verify_refund_completion",
    "coordinate_multi_seller_case",
    "verify_payment_allocation",
]


class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CustomerRequest(FrozenModel):
    language: str
    message: str
    claimed_order_id: str


class InvestigationScope(FrozenModel):
    include_customer_history: bool
    include_product_context: bool


class CaseInput(FrozenModel):
    case_id: CaseId
    customer_request: CustomerRequest
    investigation_scope: InvestigationScope
    policy_version: Literal["EC_POLICY_V2"]


class CustomerFinding(FrozenModel):
    customer_unique_id: str
    related_order_ids: tuple[str, ...]


class SellerHandoff(FrozenModel):
    seller_id: str
    shipping_limit_at: Timestamp
    handoff_variance_hours: float | None
    late_handoff: bool


class OrderProductFinding(FrozenModel):
    order_id: str
    status: str
    item_ids: tuple[str, ...]
    seller_ids: tuple[str, ...]
    product_ids: tuple[str, ...]
    category_names: tuple[str, ...]
    item_count: int
    seller_count: int
    category_count: int


class PaymentFinding(FrozenModel):
    payment_ids: tuple[str, ...]
    currency: Literal["BRL"] = "BRL"
    item_total_brl: float
    freight_total_brl: float
    expected_total_brl: float | None
    payment_total_brl: float
    difference_brl: float | None
    reconciled: bool | None
    payment_types: tuple[str, ...]
    payment_count: int


class DeliveryFinding(FrozenModel):
    delivered_at: Timestamp | None
    estimated_delivery_at: Timestamp | None
    carrier_handoff_at: Timestamp | None
    delivery_variance_hours: float | None
    seller_handoff_analysis: tuple[SellerHandoff, ...]
    late_handoff_seller_ids: tuple[str, ...]


class RankedCause(FrozenModel):
    cause_code: CauseCode
    rank: Annotated[int, Field(ge=1, le=3)]


class ResponsibleParty(FrozenModel):
    party_type: Literal["seller", "platform", "logistics_provider"]
    party_id: str


class PolicyDecision(FrozenModel):
    primary_issue: PrimaryIssue
    secondary_issues: Annotated[tuple[SecondaryIssue, ...], Field(max_length=5)]
    case_status: Literal["action_required", "no_action"]
    confidence: Annotated[float, Field(ge=0, le=1)]
    ranked_causes: tuple[RankedCause, ...]
    responsible_parties: tuple[ResponsibleParty, ...]
    recommended_refund_brl: Annotated[float, Field(ge=0)]
    resolution_actions: Annotated[tuple[ResolutionAction, ...], Field(max_length=5)]


class CaseAssessment(FrozenModel):
    primary_issue: PrimaryIssue
    secondary_issues: Annotated[tuple[SecondaryIssue, ...], Field(max_length=5)]
    case_status: Literal["action_required", "no_action"]
    confidence: Annotated[float, Field(ge=0, le=1)]


class AffectedEntities(FrozenModel):
    order_ids: Annotated[tuple[str, ...], Field(min_length=1, max_length=5)]
    item_ids: Annotated[tuple[str, ...], Field(max_length=5)]
    seller_ids: Annotated[tuple[str, ...], Field(max_length=3)]
    payment_ids: Annotated[tuple[str, ...], Field(max_length=5)]


class CustomerContext(FrozenModel):
    customer_unique_id: str
    related_order_ids: Annotated[tuple[str, ...], Field(max_length=5)]


class ProductContext(FrozenModel):
    product_ids: Annotated[tuple[str, ...], Field(max_length=5)]
    category_names: Annotated[tuple[str, ...], Field(max_length=5)]


class PaymentReconciliation(FrozenModel):
    currency: Literal["BRL"] = "BRL"
    item_total_brl: float
    freight_total_brl: float
    expected_total_brl: float | None
    payment_total_brl: float
    difference_brl: float | None
    reconciled: bool | None
    payment_types: tuple[str, ...]


class DeliveryAnalysis(FrozenModel):
    delivered_at: Timestamp | None
    estimated_delivery_at: Timestamp | None
    carrier_handoff_at: Timestamp | None
    delivery_variance_hours: float | None
    seller_handoff_analysis: tuple[SellerHandoff, ...]
    late_handoff_seller_ids: tuple[str, ...]


class RootCauseAnalysis(FrozenModel):
    ranked_causes: Annotated[tuple[RankedCause, ...], Field(max_length=3)]
    responsible_parties: Annotated[tuple[ResponsibleParty, ...], Field(max_length=3)]


class FinancialResolution(FrozenModel):
    currency: Literal["BRL"] = "BRL"
    recommended_refund_brl: Annotated[float, Field(ge=0)]


class CaseOutput(FrozenModel):
    case_id: CaseId
    case_assessment: CaseAssessment
    affected_entities: AffectedEntities
    customer_context: CustomerContext
    product_context: ProductContext
    delivery_analysis: DeliveryAnalysis
    payment_reconciliation: PaymentReconciliation
    root_cause_analysis: RootCauseAnalysis
    evidence_ids: Annotated[tuple[str, ...], Field(max_length=20)]
    financial_resolution: FinancialResolution
    resolution_actions: Annotated[tuple[ResolutionAction, ...], Field(max_length=5)]


class AgentAdvisory(FrozenModel):
    summary: str
    risk_flags: tuple[str, ...] = ()
