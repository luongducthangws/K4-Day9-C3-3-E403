from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final

import polars as pl


@dataclass(frozen=True, slots=True)
class DataPaths:
    root: Path

    def csv(self, name: str) -> Path:
        return self.root / name


class OlistRepository:
    ORDERS: Final = "olist_orders_dataset.csv"
    CUSTOMERS: Final = "olist_customers_dataset.csv"
    ITEMS: Final = "olist_order_items_dataset.csv"
    PAYMENTS: Final = "olist_order_payments_dataset.csv"
    PRODUCTS: Final = "olist_products_dataset.csv"

    def __init__(self, data_dir: Path) -> None:
        paths = DataPaths(data_dir)
        self.orders = pl.read_csv(paths.csv(self.ORDERS), infer_schema_length=10000)
        self.customers = pl.read_csv(paths.csv(self.CUSTOMERS), infer_schema_length=10000)
        self.items = pl.read_csv(paths.csv(self.ITEMS), infer_schema_length=10000)
        self.payments = pl.read_csv(paths.csv(self.PAYMENTS), infer_schema_length=10000)
        self.products = pl.read_csv(paths.csv(self.PRODUCTS), infer_schema_length=10000)

    def order(self, order_id: str) -> pl.DataFrame:
        return self.orders.filter(pl.col("order_id") == order_id)

    def customer_for_order(self, order_id: str) -> pl.DataFrame:
        return self.order(order_id).join(self.customers, on="customer_id", how="inner")

    def related_orders(self, customer_unique_id: str, excluded_order_id: str) -> pl.DataFrame:
        return (
            self.customers.filter(pl.col("customer_unique_id") == customer_unique_id)
            .join(self.orders, on="customer_id", how="inner")
            .filter(pl.col("order_id") != excluded_order_id)
            .sort("order_purchase_timestamp")
        )

    def order_items(self, order_id: str) -> pl.DataFrame:
        return self.items.filter(pl.col("order_id") == order_id).sort("order_item_id")

    def order_products(self, order_id: str) -> pl.DataFrame:
        return self.order_items(order_id).join(self.products, on="product_id", how="left")

    def order_payments(self, order_id: str) -> pl.DataFrame:
        return self.payments.filter(pl.col("order_id") == order_id).sort("payment_sequential")
