from typing import Dict, List, Any, Optional

class CustomerProductAgent:
    def __init__(self, data_loader):
        self.data_loader = data_loader

    def analyze(self, order_data: Dict[str, Any], items: List[Dict[str, Any]]) -> Dict[str, Any]:
        customer_id = order_data.get('customer_id')
        customer_unique_id = None
        related_order_ids = []

        if customer_id:
            cust_info = self.data_loader.get_customer(customer_id)
            if cust_info:
                customer_unique_id = cust_info.get('customer_unique_id')
                if customer_unique_id:
                    related_order_ids = self.data_loader.get_related_orders(
                        customer_unique_id, order_data.get('order_id')
                    )

        product_ids = []
        category_names = []

        for item in items:
            pid = item.get('product_id')
            if pid and pid not in product_ids:
                product_ids.append(pid)
                prod_info = self.data_loader.get_product(pid)
                if prod_info:
                    cat_eng = prod_info.get('category_name_english')
                    if cat_eng and cat_eng not in category_names:
                        category_names.append(cat_eng)

        return {
            "customer_context": {
                "customer_unique_id": customer_unique_id,
                "related_order_ids": related_order_ids[:5]
            },
            "product_context": {
                "product_ids": product_ids[:5],
                "category_names": category_names[:5]
            }
        }
