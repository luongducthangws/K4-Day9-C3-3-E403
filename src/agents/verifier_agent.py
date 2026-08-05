from typing import Dict, List, Any

class VerifierAgent:
    def verify_and_clean(self, result: Dict[str, Any], has_items: bool) -> Dict[str, Any]:
        # Enforce null rules if no items
        if not has_items:
            # Only expected_total, difference and reconciled are undefined without items.
            # item/freight totals are sums over an empty set, i.e. 0.
            result['payment_reconciliation']['item_total_brl'] = 0.0
            result['payment_reconciliation']['freight_total_brl'] = 0.0
            result['payment_reconciliation']['expected_total_brl'] = None
            result['payment_reconciliation']['difference_brl'] = None
            result['payment_reconciliation']['reconciled'] = None
            result['delivery_analysis']['seller_handoff_analysis'] = []
            result['affected_entities']['item_ids'] = []
            result['affected_entities']['seller_ids'] = []
            result['product_context']['product_ids'] = []
            result['product_context']['category_names'] = []

        # Enforce array limits
        ae = result.get('affected_entities', {})
        ae['order_ids'] = ae.get('order_ids', [])[:5]
        ae['item_ids'] = ae.get('item_ids', [])[:5]
        ae['seller_ids'] = ae.get('seller_ids', [])[:3]
        ae['payment_ids'] = ae.get('payment_ids', [])[:5]

        cc = result.get('customer_context', {})
        cc['related_order_ids'] = cc.get('related_order_ids', [])[:5]

        pc = result.get('product_context', {})
        pc['product_ids'] = pc.get('product_ids', [])[:5]
        pc['category_names'] = pc.get('category_names', [])[:5]

        rca = result.get('root_cause_analysis', {})
        rca['ranked_causes'] = rca.get('ranked_causes', [])[:3]
        rca['responsible_parties'] = rca.get('responsible_parties', [])[:3]

        result['evidence_ids'] = result.get('evidence_ids', [])[:20]
        result['resolution_actions'] = result.get('resolution_actions', [])[:5]

        # Check confidence
        conf = result.get('case_assessment', {}).get('confidence', 0.95)
        conf = max(0.0, min(1.0, float(conf)))
        result['case_assessment']['confidence'] = round(conf, 2)

        # Check case_status
        refund = result.get('financial_resolution', {}).get('recommended_refund_brl', 0.0) or 0.0
        result['case_assessment']['case_status'] = "action_required" if refund > 0 else "no_action"

        return result
