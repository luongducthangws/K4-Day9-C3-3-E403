from datetime import datetime
import pandas as pd
from typing import Dict, List, Any, Optional

def parse_dt(dt_str: Any) -> Optional[datetime]:
    if pd.isna(dt_str) or not dt_str:
        return None
    try:
        return datetime.strptime(str(dt_str).strip(), "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None

def format_dt(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    return dt.strftime("%Y-%m-%d %H:%M:%S")

class DeliveryAgent:
    def __init__(self, data_loader):
        self.data_loader = data_loader

    def analyze(self, order_id: str, order_data: Dict[str, Any], items: List[Dict[str, Any]]) -> Dict[str, Any]:
        delivered_dt = parse_dt(order_data.get('order_delivered_customer_date'))
        estimated_dt = parse_dt(order_data.get('order_estimated_delivery_date'))
        carrier_dt = parse_dt(order_data.get('order_delivered_carrier_date'))

        delivery_variance_hours = None
        if delivered_dt and estimated_dt:
            diff_seconds = (delivered_dt - estimated_dt).total_seconds()
            delivery_variance_hours = round(diff_seconds / 3600.0, 2)

        seller_handoff_analysis = []
        late_handoff_seller_ids = []

        if items:
            # Group items by seller_id to find earliest shipping_limit_date for each seller
            seller_items: Dict[str, List[Dict[str, Any]]] = {}
            for item in items:
                sid = item.get('seller_id')
                if sid:
                    seller_items.setdefault(sid, []).append(item)

            for sid, s_items in seller_items.items():
                limits = [parse_dt(it.get('shipping_limit_date')) for it in s_items if parse_dt(it.get('shipping_limit_date'))]
                earliest_limit = min(limits) if limits else None
                
                handoff_variance_hours = None
                late_handoff = False
                
                if carrier_dt and earliest_limit:
                    diff_sec = (carrier_dt - earliest_limit).total_seconds()
                    handoff_variance_hours = round(diff_sec / 3600.0, 2)
                    if handoff_variance_hours > 0:
                        late_handoff = True

                if late_handoff and sid not in late_handoff_seller_ids:
                    late_handoff_seller_ids.append(sid)

                seller_handoff_analysis.append({
                    "seller_id": sid,
                    "shipping_limit_at": format_dt(earliest_limit),
                    "handoff_variance_hours": handoff_variance_hours,
                    "late_handoff": late_handoff
                })

        return {
            "delivered_at": format_dt(delivered_dt),
            "estimated_delivery_at": format_dt(estimated_dt),
            "carrier_handoff_at": format_dt(carrier_dt),
            "delivery_variance_hours": delivery_variance_hours,
            "seller_handoff_analysis": seller_handoff_analysis,
            "late_handoff_seller_ids": late_handoff_seller_ids
        }
