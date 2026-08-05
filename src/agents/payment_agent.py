from typing import Dict, List, Any, Optional
import pandas as pd

class PaymentAgent:
    def __init__(self, data_loader):
        self.data_loader = data_loader

    def analyze(self, order_id: str, items: List[Dict[str, Any]], payments: List[Dict[str, Any]]) -> Dict[str, Any]:
        payment_types = []
        payment_total_brl = 0.0
        
        for p in payments:
            ptype = p.get('payment_type')
            if ptype and ptype not in payment_types:
                payment_types.append(ptype)
            pval = p.get('payment_value')
            if pd.notna(pval):
                payment_total_brl += float(pval)

        payment_total_brl = round(payment_total_brl, 2)

        if not items:
            # Order with no items: totals over an empty set are 0, but there is nothing
            # to reconcile against, so expected/difference/reconciled stay undefined.
            return {
                "currency": "BRL",
                "item_total_brl": 0.0,
                "freight_total_brl": 0.0,
                "expected_total_brl": None,
                "payment_total_brl": payment_total_brl,
                "difference_brl": None,
                "reconciled": None,
                "payment_types": payment_types
            }

        item_total_brl = sum(float(it.get('price', 0.0)) for it in items)
        freight_total_brl = sum(float(it.get('freight_value', 0.0)) for it in items)

        item_total_brl = round(item_total_brl, 2)
        freight_total_brl = round(freight_total_brl, 2)
        expected_total_brl = round(item_total_brl + freight_total_brl, 2)

        difference_brl = round(payment_total_brl - expected_total_brl, 2)
        reconciled = abs(difference_brl) <= 0.10

        return {
            "currency": "BRL",
            "item_total_brl": item_total_brl,
            "freight_total_brl": freight_total_brl,
            "expected_total_brl": expected_total_brl,
            "payment_total_brl": payment_total_brl,
            "difference_brl": difference_brl,
            "reconciled": reconciled,
            "payment_types": payment_types
        }
