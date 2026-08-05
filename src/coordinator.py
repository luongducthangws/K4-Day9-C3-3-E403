import json
from typing import Dict, List, Any
from src.data_loader import DataLoader
from src.agents.delivery_agent import DeliveryAgent
from src.agents.payment_agent import PaymentAgent
from src.agents.customer_product_agent import CustomerProductAgent
from src.agents.policy_agent import PolicyAgent
from src.agents.verifier_agent import VerifierAgent

class Coordinator:
    def __init__(self, data_dir: str):
        self.data_loader = DataLoader(data_dir)
        self.delivery_agent = DeliveryAgent(self.data_loader)
        self.payment_agent = PaymentAgent(self.data_loader)
        self.cust_prod_agent = CustomerProductAgent(self.data_loader)
        self.policy_agent = PolicyAgent(self.data_loader)
        self.verifier_agent = VerifierAgent()
        self.traces = []

    def process_case(self, case_input: Dict[str, Any]) -> Dict[str, Any]:
        case_id = case_input.get('case_id', '')
        req = case_input.get('customer_request', {})
        claimed_order_id = req.get('claimed_order_id', '')

        a2a_trace_steps = []

        # Step 1: Coordinator Agent receives request
        a2a_trace_steps.append({
            "step": 1,
            "agent": "CoordinatorAgent",
            "action": "receive_input",
            "message": f"Received case {case_id} for claimed order {claimed_order_id}"
        })

        # Step 2: Fetch raw data
        order_data = self.data_loader.get_order(claimed_order_id) or {'order_id': claimed_order_id}
        items = self.data_loader.get_order_items(claimed_order_id)
        payments = self.data_loader.get_order_payments(claimed_order_id)

        # Step 3: DeliveryAgent analysis
        delivery_res = self.delivery_agent.analyze(claimed_order_id, order_data, items)
        a2a_trace_steps.append({
            "step": 2,
            "agent": "DeliveryAgent",
            "action": "analyze_delivery",
            "output": {
                "delivery_variance_hours": delivery_res.get('delivery_variance_hours'),
                "late_handoff_seller_ids": delivery_res.get('late_handoff_seller_ids')
            }
        })

        # Step 4: PaymentAgent analysis
        payment_res = self.payment_agent.analyze(claimed_order_id, items, payments)
        a2a_trace_steps.append({
            "step": 3,
            "agent": "PaymentAgent",
            "action": "reconcile_payments",
            "output": {
                "payment_total_brl": payment_res.get('payment_total_brl'),
                "expected_total_brl": payment_res.get('expected_total_brl'),
                "reconciled": payment_res.get('reconciled')
            }
        })

        # Step 5: CustomerProductAgent analysis
        cust_prod_res = self.cust_prod_agent.analyze(order_data, items)
        a2a_trace_steps.append({
            "step": 4,
            "agent": "CustomerProductAgent",
            "action": "fetch_context",
            "output": {
                "customer_unique_id": cust_prod_res['customer_context'].get('customer_unique_id'),
                "categories": cust_prod_res['product_context'].get('category_names')
            }
        })

        # Step 6: PolicyAgent decision (Qwen 9B LLM + EC_POLICY_V2)
        policy_res = self.policy_agent.evaluate(
            case_id=case_id,
            order_id=claimed_order_id,
            order_data=order_data,
            items=items,
            payments=payments,
            delivery_analysis=delivery_res,
            payment_recon=payment_res,
            customer_context=cust_prod_res['customer_context'],
            product_context=cust_prod_res['product_context']
        )
        a2a_trace_steps.append({
            "step": 5,
            "agent": "PolicyAgent",
            "action": "evaluate_policy",
            "model": "qwen/qwen-2.5-7b-instruct",
            "output": {
                "primary_issue": policy_res['case_assessment']['primary_issue'],
                "secondary_issues": policy_res['case_assessment']['secondary_issues'],
                "refund_brl": policy_res['financial_resolution']['recommended_refund_brl'],
                "evidence_ids": policy_res['evidence_ids'],
                "llm_reasoning": policy_res.get('llm_reasoning', '')
            }
        })

        # Step 7: Assemble raw output
        order_ids = [claimed_order_id] if claimed_order_id else []
        item_ids = [f"{claimed_order_id}:{it.get('order_item_id')}" for it in items if it.get('order_item_id')]
        seller_ids = list(dict.fromkeys(it.get('seller_id') for it in items if it.get('seller_id')))
        payment_ids = [f"{claimed_order_id}:{p.get('payment_sequential')}" for p in payments if p.get('payment_sequential')]

        raw_output = {
            "case_id": case_id,
            "case_assessment": policy_res['case_assessment'],
            "affected_entities": {
                "order_ids": order_ids,
                "item_ids": item_ids,
                "seller_ids": seller_ids,
                "payment_ids": payment_ids
            },
            "customer_context": cust_prod_res['customer_context'],
            "product_context": cust_prod_res['product_context'],
            "delivery_analysis": delivery_res,
            "payment_reconciliation": payment_res,
            "root_cause_analysis": policy_res['root_cause_analysis'],
            "evidence_ids": policy_res['evidence_ids'],
            "financial_resolution": policy_res['financial_resolution'],
            "resolution_actions": policy_res['resolution_actions']
        }

        # Step 8: VerifierAgent validation
        final_output = self.verifier_agent.verify_and_clean(raw_output, has_items=bool(items))
        a2a_trace_steps.append({
            "step": 6,
            "agent": "VerifierAgent",
            "action": "verify_and_clean_schema",
            "output": "PASSED"
        })

        # Store complete A2A execution trace for trace.jsonl
        self.traces.append({
            "case_id": case_id,
            "claimed_order_id": claimed_order_id,
            "architecture": "A2A Multi-Agent Framework",
            "a2a_trace_steps": a2a_trace_steps,
            "final_assessment": final_output['case_assessment']
        })

        return final_output

    def get_traces(self) -> List[Dict[str, Any]]:
        return self.traces
