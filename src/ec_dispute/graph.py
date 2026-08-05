from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from .agents import (
    CustomerAgent,
    DeliveryAgent,
    OrderProductAgent,
    PaymentAgent,
    PolicyAgent,
    VerifierAgent,
)
from .data_store import OlistDataStore
from .ollama_client import OllamaPolicyClient
from .state import InvestigationState
from .trace import TraceWriter


class InvestigationGraph:
    def __init__(
        self,
        store: OlistDataStore,
        trace: TraceWriter,
        model_client: OllamaPolicyClient | None = None,
    ) -> None:
        self.store = store
        self.trace = trace
        self.customer_agent = CustomerAgent(store)
        self.order_product_agent = OrderProductAgent(store)
        self.payment_agent = PaymentAgent(store)
        self.delivery_agent = DeliveryAgent()
        self.policy_agent = PolicyAgent(model_client)
        self.verifier_agent = VerifierAgent(store)
        self.graph = self._build()

    @staticmethod
    def _case_id(state: InvestigationState) -> str:
        return state["case"]["case_id"]

    def _build(self):
        builder = StateGraph(InvestigationState)
        builder.add_node("coordinator_intake", self._coordinator_intake)
        builder.add_node("customer_agent", self._customer)
        builder.add_node("order_product_agent", self._order_product)
        builder.add_node("payment_agent", self._payment)
        builder.add_node("delivery_agent", self._delivery)
        builder.add_node("policy_agent", self._policy)
        builder.add_node("coordinator_assembly", self._assemble)
        builder.add_node("verifier_agent", self._verify)

        builder.add_edge(START, "coordinator_intake")
        builder.add_edge("coordinator_intake", "customer_agent")
        builder.add_edge("customer_agent", "order_product_agent")
        builder.add_edge("order_product_agent", "payment_agent")
        builder.add_edge("payment_agent", "delivery_agent")
        builder.add_edge("delivery_agent", "policy_agent")
        builder.add_edge("policy_agent", "coordinator_assembly")
        builder.add_edge("coordinator_assembly", "verifier_agent")
        builder.add_edge("verifier_agent", END)
        return builder.compile()

    def invoke(self, case: dict[str, Any]) -> dict[str, Any]:
        result = self.graph.invoke({"case": case})
        return result["output"]

    def _coordinator_intake(self, state: InvestigationState) -> dict[str, Any]:
        case = state["case"]
        order_id = case["customer_request"]["claimed_order_id"]
        order = self.store.require_order(order_id)
        if case.get("policy_version") != "EC_POLICY_V2":
            raise ValueError(f"Unsupported policy: {case.get('policy_version')!r}")
        self.trace.record(
            case["case_id"],
            "coordinator_agent",
            "case_accepted",
            "input_file",
            "customer_agent",
            {"claimed_order_id": order_id, "order_status": order["order_status"]},
        )
        return {"order": order}

    def _customer(self, state: InvestigationState) -> dict[str, Any]:
        result = self.customer_agent.run(state["order"])
        self.trace.record(
            self._case_id(state),
            self.customer_agent.name,
            "customer_context_ready",
            "coordinator_agent",
            "order_product_agent",
            {
                "customer_unique_id": result["customer_unique_id"],
                "related_order_count": len(result["related_order_ids"]),
            },
        )
        return {"customer_result": result}

    def _order_product(self, state: InvestigationState) -> dict[str, Any]:
        result = self.order_product_agent.run(state["order"])
        self.trace.record(
            self._case_id(state),
            self.order_product_agent.name,
            "order_product_context_ready",
            "customer_agent",
            "payment_agent",
            {
                "item_count": result["item_count"],
                "seller_count": result["seller_count"],
                "category_count": result["category_count"],
            },
        )
        return {"order_product_result": result}

    def _payment(self, state: InvestigationState) -> dict[str, Any]:
        result = self.payment_agent.run(
            state["order"], state["order_product_result"]["items"]
        )
        self.trace.record(
            self._case_id(state),
            self.payment_agent.name,
            "payment_reconciliation_ready",
            "order_product_agent",
            "delivery_agent",
            {
                "payment_count": result["payment_count"],
                "payment_total_brl": result["payment_total_brl"],
                "reconciled": result["reconciled"],
            },
        )
        return {"payment_result": result}

    def _delivery(self, state: InvestigationState) -> dict[str, Any]:
        result = self.delivery_agent.run(
            state["order"], state["order_product_result"]["items"]
        )
        self.trace.record(
            self._case_id(state),
            self.delivery_agent.name,
            "delivery_analysis_ready",
            "payment_agent",
            "policy_agent",
            {
                "delivery_variance_hours": result["delivery_variance_hours"],
                "late_handoff_seller_ids": result["late_handoff_seller_ids"],
            },
        )
        return {"delivery_result": result}

    def _policy(self, state: InvestigationState) -> dict[str, Any]:
        result = self.policy_agent.run(
            state["order"],
            state["customer_result"],
            state["order_product_result"],
            state["payment_result"],
            state["delivery_result"],
        )
        self.trace.record(
            self._case_id(state),
            self.policy_agent.name,
            "policy_decision_ready",
            "delivery_agent",
            "coordinator_agent",
            {
                "primary_issue": result["primary_issue"],
                "secondary_issues": result["secondary_issues"],
                "recommended_refund_brl": result["recommended_refund_brl"],
                "model_used": result["model_audit"]["used"],
                "model_id": result["model_audit"].get("model_id"),
                "model_reason": result["model_audit"].get("reason"),
                "model_guardrail_match": result["model_audit"]["guardrail_match"],
                "model_metrics": result["model_audit"].get("metrics"),
            },
        )
        return {"policy_result": result}

    def _assemble(self, state: InvestigationState) -> dict[str, Any]:
        case = state["case"]
        order = state["order"]
        customer = state["customer_result"]
        product = state["order_product_result"]
        payment = state["payment_result"]
        delivery = state["delivery_result"]
        policy = state["policy_result"]
        order_id = order["order_id"]

        evidence = [f"order:{order_id}"]
        evidence.extend(f"item:{item_id}" for item_id in product["item_ids"])
        evidence.extend(f"payment:{payment_id}" for payment_id in payment["payment_ids"])
        evidence.extend(
            f"seller:{party['party_id']}"
            for party in policy["responsible_parties"]
            if party["party_type"] == "seller"
        )
        evidence.append(f"policy:{policy['root_cause']}")

        output = {
            "case_id": case["case_id"],
            "case_assessment": {
                "primary_issue": policy["primary_issue"],
                "secondary_issues": policy["secondary_issues"],
                "case_status": policy["case_status"],
                "confidence": policy["confidence"],
            },
            "affected_entities": {
                "order_ids": [order_id],
                "item_ids": product["item_ids"],
                "seller_ids": product["seller_ids"],
                "payment_ids": payment["payment_ids"],
            },
            "customer_context": {
                "customer_unique_id": customer["customer_unique_id"],
                "related_order_ids": customer["related_order_ids"],
            },
            "product_context": {
                "product_ids": product["product_ids"],
                "category_names": product["category_names"],
            },
            "delivery_analysis": delivery,
            "payment_reconciliation": {
                key: payment[key]
                for key in (
                    "currency",
                    "item_total_brl",
                    "freight_total_brl",
                    "expected_total_brl",
                    "payment_total_brl",
                    "difference_brl",
                    "reconciled",
                    "payment_types",
                )
            },
            "root_cause_analysis": {
                "ranked_causes": [{"cause_code": policy["root_cause"], "rank": 1}],
                "responsible_parties": policy["responsible_parties"],
            },
            "evidence_ids": evidence[:20],
            "financial_resolution": {
                "currency": "BRL",
                "recommended_refund_brl": policy["recommended_refund_brl"],
            },
            "resolution_actions": policy["resolution_actions"],
        }
        self.trace.record(
            case["case_id"],
            "coordinator_agent",
            "output_assembled",
            "policy_agent",
            "verifier_agent",
            {"evidence_count": len(output["evidence_ids"])},
        )
        return {"output": output}

    def _verify(self, state: InvestigationState) -> dict[str, Any]:
        verification = self.verifier_agent.run(state["output"])
        self.trace.record(
            self._case_id(state),
            self.verifier_agent.name,
            "case_verified",
            "coordinator_agent",
            "output_file",
            verification,
        )
        return {"verification": verification}
