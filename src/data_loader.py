import pandas as pd
import os
from typing import Dict, List, Any, Optional

class DataLoader:
    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        
        # Load CSVs with specific dtypes to save memory
        orders_path = os.path.join(data_dir, "olist_orders_dataset.csv")
        items_path = os.path.join(data_dir, "olist_order_items_dataset.csv")
        payments_path = os.path.join(data_dir, "olist_order_payments_dataset.csv")
        customers_path = os.path.join(data_dir, "olist_customers_dataset.csv")
        products_path = os.path.join(data_dir, "olist_products_dataset.csv")
        category_trans_path = os.path.join(data_dir, "product_category_name_translation.csv")

        self.orders_df = pd.read_csv(orders_path, dtype=str)
        self.items_df = pd.read_csv(items_path, dtype={'price': float, 'freight_value': float, 'order_item_id': int}, low_memory=False)
        self.payments_df = pd.read_csv(payments_path, dtype={'payment_sequential': int, 'payment_value': float}, low_memory=False)
        self.customers_df = pd.read_csv(customers_path, dtype=str)
        self.products_df = pd.read_csv(products_path, dtype=str)
        
        if os.path.exists(category_trans_path):
            self.category_trans_df = pd.read_csv(category_trans_path, dtype=str)
            self.cat_map = dict(zip(self.category_trans_df['product_category_name'], 
                                   self.category_trans_df['product_category_name_english']))
        else:
            self.cat_map = {}

    def get_order(self, order_id: str) -> Optional[Dict[str, Any]]:
        row = self.orders_df[self.orders_df['order_id'] == order_id]
        if row.empty:
            return None
        return row.iloc[0].to_dict()

    def get_order_items(self, order_id: str) -> List[Dict[str, Any]]:
        rows = self.items_df[self.items_df['order_id'] == order_id]
        if rows.empty:
            return []
        return rows.to_dict(orient='records')

    def get_order_payments(self, order_id: str) -> List[Dict[str, Any]]:
        # Keep the source CSV row order: output arrays must stay stable relative to the data.
        rows = self.payments_df[self.payments_df['order_id'] == order_id]
        if rows.empty:
            return []
        return rows.to_dict(orient='records')

    def get_customer(self, customer_id: str) -> Optional[Dict[str, Any]]:
        row = self.customers_df[self.customers_df['customer_id'] == customer_id]
        if row.empty:
            return None
        return row.iloc[0].to_dict()

    def get_related_orders(self, customer_unique_id: str, current_order_id: str) -> List[str]:
        cust_ids = self.customers_df[self.customers_df['customer_unique_id'] == customer_unique_id]['customer_id'].unique()
        related_orders = self.orders_df[self.orders_df['customer_id'].isin(cust_ids)]['order_id'].tolist()
        return [oid for oid in related_orders if oid != current_order_id]

    def get_product(self, product_id: str) -> Optional[Dict[str, Any]]:
        row = self.products_df[self.products_df['product_id'] == product_id]
        if row.empty:
            return None
        res = row.iloc[0].to_dict()
        # Report the category exactly as stored in products.csv. The English translation is
        # kept alongside for reasoning only: it is not a value that exists in the source data.
        cat_pt = res.get('product_category_name')
        cat_pt = cat_pt if pd.notna(cat_pt) else None
        res['category_name'] = cat_pt
        res['category_name_english'] = self.cat_map.get(cat_pt) if cat_pt else None
        return res
