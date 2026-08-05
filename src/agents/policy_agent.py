import os
import json
from typing import Dict, List, Any, Optional
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

MODEL_NAME = "qwen/qwen-2.5-7b-instruct"

class PolicyAgent:
    def __init__(self, data_loader):
        self.data_loader = data_loader
        api_key = os.getenv("OPENROUTER_API_KEY")
        if api_key:
            self.client = OpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=api_key.strip(),
            )
        else:
            self.client = None

    def call_llm_reasoning(self, case_id: str, prompt_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calls Qwen LLM via OpenRouter for high-level policy reasoning and confidence scoring."""
        if not self.client:
            return {"confidence": 0.95, "llm_summary": "LLM client not configured"}

        system_prompt = (
            "You are an AI Dispute Resolution Policy Agent for an e-commerce platform. "
            "Judge how certain the decision is based on the evidence given: lower confidence when key "
            "timestamps/amounts are missing or a rule was applied by a narrow margin, higher confidence when "
            "the evidence is complete and unambiguous. Return a JSON object with 'confidence' (a float between "
            "0.0 and 1.0, vary it case by case, do not default to a round number) and 'reasoning' (a short "
            "1-sentence Vietnamese summary of the decision)."
        )

        user_prompt = f"""
Case ID: {case_id}
Context:
{json.dumps(prompt_data, ensure_ascii=False, indent=2)}

Respond ONLY with a valid JSON object shaped like {{"confidence": <float>, "reasoning": <string>}}.
"""

        try:
            response = self.client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.1,
                max_tokens=150
            )
            content = response.choices[0].message.content.strip()
            # Clean markdown code block formatting if present
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            data = json.loads(content.strip())
            return {
                "confidence": float(data.get("confidence", 0.95)),
                "llm_summary": str(data.get("reasoning", ""))
            }
        except Exception as e:
            return {"confidence": 0.95, "llm_summary": f"Fallback: {str(e)}"}

    def evaluate(self, 
                 case_id: str,
                 order_id: str,
                 order_data: Dict[str, Any], 
                 items: List[Dict[str, Any]], 
                 payments: List[Dict[str, Any]], 
                 delivery_analysis: Dict[str, Any], 
                 payment_recon: Dict[str, Any],
                 customer_context: Dict[str, Any],
                 product_context: Dict[str, Any]) -> Dict[str, Any]:

        order_status = order_data.get('order_status', '')
        payment_total = payment_recon.get('payment_total_brl', 0.0) or 0.0
        freight_total = payment_recon.get('freight_total_brl', 0.0) or 0.0
        delivery_var = delivery_analysis.get('delivery_variance_hours')
        late_sellers = delivery_analysis.get('late_handoff_seller_ids', [])
        reconciled = payment_recon.get('reconciled')

        primary_issue = "unsupported_late_claim"
        root_cause_code = "DELIVERY_WITHIN_ESTIMATE"
        responsible_parties = []
        recommended_refund_brl = 0.0
        primary_action = "reject_late_refund"

        # 1. canceled_order_paid
        if order_status == 'canceled' and payment_total > 0:
            primary_issue = "canceled_order_paid"
            root_cause_code = "ORDER_CANCELED_AFTER_PAYMENT"
            responsible_parties = [{"party_type": "platform", "party_id": "OLIST_PLATFORM"}]
            recommended_refund_brl = payment_total
            primary_action = "issue_full_refund"

        # 2. unavailable_order_paid
        elif order_status == 'unavailable' and payment_total > 0:
            primary_issue = "unavailable_order_paid"
            root_cause_code = "ORDER_UNAVAILABLE_AFTER_PAYMENT"
            responsible_parties = [{"party_type": "platform", "party_id": "OLIST_PLATFORM"}]
            recommended_refund_brl = payment_total
            primary_action = "issue_full_refund"

        # 3. late_delivery_seller
        elif delivery_var is not None and delivery_var > 0 and len(late_sellers) > 0:
            primary_issue = "late_delivery_seller"
            root_cause_code = "SELLER_HANDOFF_AFTER_LIMIT"
            responsible_parties = [{"party_type": "seller", "party_id": sid} for sid in late_sellers]
            recommended_refund_brl = freight_total
            primary_action = "refund_freight"

        # 4. late_delivery_logistics
        elif delivery_var is not None and delivery_var > 0 and len(late_sellers) == 0:
            primary_issue = "late_delivery_logistics"
            root_cause_code = "CARRIER_DELIVERED_AFTER_ESTIMATE"
            responsible_parties = [{"party_type": "logistics_provider", "party_id": "LOGISTICS_PROVIDER"}]
            recommended_refund_brl = freight_total
            primary_action = "refund_freight"

        # 5. valid_split_payment
        elif len(payments) >= 2 and reconciled is True:
            primary_issue = "valid_split_payment"
            root_cause_code = "MULTIPLE_PAYMENTS_RECONCILED"
            responsible_parties = []
            recommended_refund_brl = 0.0
            primary_action = "explain_valid_split_payment"

        # 6. unsupported_late_claim (Fallback)
        else:
            primary_issue = "unsupported_late_claim"
            root_cause_code = "DELIVERY_WITHIN_ESTIMATE"
            responsible_parties = []
            recommended_refund_brl = 0.0
            primary_action = "reject_late_refund"

        # Secondary Issues in strict order
        secondary_issues = []
        unique_sellers = list(dict.fromkeys(it.get('seller_id') for it in items if it.get('seller_id')))
        categories = product_context.get('category_names', [])
        related_orders = customer_context.get('related_order_ids', [])

        if len(items) >= 2:
            secondary_issues.append("multi_item_order")
        if len(unique_sellers) >= 2:
            secondary_issues.append("multi_seller_order")
        if len(payments) >= 2:
            secondary_issues.append("split_payment")
        if len(related_orders) >= 1:
            secondary_issues.append("repeat_customer")
        if len(categories) >= 2:
            secondary_issues.append("multiple_categories")

        # Resolution Actions
        actions = [primary_action]

        if primary_issue == "late_delivery_seller":
            actions.append("review_seller_handoff")
        elif primary_issue == "late_delivery_logistics":
            actions.append("review_carrier_delay")

        if primary_issue in ("canceled_order_paid", "unavailable_order_paid"):
            actions.append("verify_refund_completion")

        if "multi_seller_order" in secondary_issues:
            actions.append("coordinate_multi_seller_case")

        if "split_payment" in secondary_issues and primary_issue != "valid_split_payment":
            actions.append("verify_payment_allocation")

        # Evidence IDs
        evidence_ids = []
        evidence_ids.append(f"order:{order_id}")

        for item in items:
            item_seq = item.get('order_item_id')
            if item_seq:
                evidence_ids.append(f"item:{order_id}:{item_seq}")

        for p in payments:
            p_seq = p.get('payment_sequential')
            if p_seq:
                evidence_ids.append(f"payment:{order_id}:{p_seq}")

        for party in responsible_parties:
            if party.get('party_type') == 'seller':
                evidence_ids.append(f"seller:{party.get('party_id')}")

        evidence_ids.append(f"policy:{root_cause_code}")

        case_status = "action_required" if recommended_refund_brl > 0 else "no_action"

        # Call OpenRouter Qwen LLM for reasoning and confidence
        llm_input = {
            "order_status": order_status,
            "primary_issue": primary_issue,
            "delivery_variance_hours": delivery_var,
            "payment_reconciled": reconciled,
            "refund_brl": recommended_refund_brl
        }
        llm_result = self.call_llm_reasoning(case_id, llm_input)

        # Every rule above is deterministic, so certainty tracks whether the evidence that rule
        # actually depends on is present -- not whether the record is complete in general. A
        # canceled order has no delivery timestamps by definition, and that absence says nothing
        # about how sure we are that it was canceled after payment.
        if primary_issue in ("canceled_order_paid", "unavailable_order_paid"):
            required_present = bool(order_status) and bool(payments)
        elif primary_issue in ("late_delivery_seller", "late_delivery_logistics"):
            required_present = delivery_var is not None and bool(items)
        elif primary_issue == "valid_split_payment":
            required_present = len(payments) >= 2 and reconciled is True
        else:
            required_present = delivery_var is not None and reconciled is not False
        confidence = 0.99 if required_present else 0.85

        return {
            "case_assessment": {
                "primary_issue": primary_issue,
                "secondary_issues": secondary_issues,
                "case_status": case_status,
                "confidence": confidence
            },
            "root_cause_analysis": {
                "ranked_causes": [
                    {"cause_code": root_cause_code, "rank": 1}
                ],
                "responsible_parties": responsible_parties
            },
            "financial_resolution": {
                "currency": "BRL",
                "recommended_refund_brl": round(recommended_refund_brl, 2)
            },
            "resolution_actions": actions,
            "evidence_ids": evidence_ids,
            "llm_reasoning": llm_result.get("llm_summary", "")
        }
