'use strict';

const path = require('node:path');
const { readCsv } = require('./lib/csv');
const { unique } = require('./lib/utils');

function indexMany(rows, key) {
  const result = new Map();
  for (const row of rows) {
    const value = row[key];
    if (!result.has(value)) result.set(value, []);
    result.get(value).push(row);
  }
  return result;
}

function indexOne(rows, key) {
  return new Map(rows.map((row) => [row[key], row]));
}

class DataRepository {
  constructor(dataDir) {
    this.orders = readCsv(path.join(dataDir, 'olist_orders_dataset.csv'));
    this.customers = readCsv(path.join(dataDir, 'olist_customers_dataset.csv'));
    this.items = readCsv(path.join(dataDir, 'olist_order_items_dataset.csv'));
    this.payments = readCsv(path.join(dataDir, 'olist_order_payments_dataset.csv'));
    this.products = readCsv(path.join(dataDir, 'olist_products_dataset.csv'));
    this.sellers = readCsv(path.join(dataDir, 'olist_sellers_dataset.csv'));

    this.orderById = indexOne(this.orders, 'order_id');
    this.customerById = indexOne(this.customers, 'customer_id');
    this.itemsByOrder = indexMany(this.items, 'order_id');
    this.paymentsByOrder = indexMany(this.payments, 'order_id');
    this.productById = indexOne(this.products, 'product_id');
    this.sellerById = indexOne(this.sellers, 'seller_id');

    this.ordersByUniqueCustomer = new Map();
    for (const order of this.orders) {
      const customer = this.customerById.get(order.customer_id);
      if (!customer) continue;
      const uniqueId = customer.customer_unique_id;
      if (!this.ordersByUniqueCustomer.has(uniqueId)) this.ordersByUniqueCustomer.set(uniqueId, []);
      this.ordersByUniqueCustomer.get(uniqueId).push(order);
    }
  }

  getOrderBundle(orderId) {
    const order = this.orderById.get(orderId);
    if (!order) throw new Error(`Order not found: ${orderId}`);
    const customer = this.customerById.get(order.customer_id);
    if (!customer) throw new Error(`Customer not found for order: ${orderId}`);
    const items = this.itemsByOrder.get(orderId) ?? [];
    const payments = this.paymentsByOrder.get(orderId) ?? [];
    return { order, customer, items, payments };
  }

  getDatasetCounts() {
    return {
      orders: this.orders.length,
      customers: this.customers.length,
      items: this.items.length,
      payments: this.payments.length,
      products: this.products.length,
      sellers: this.sellers.length
    };
  }

  getKnownEvidenceSets(orderId) {
    const { order, items, payments } = this.getOrderBundle(orderId);
    return {
      orders: new Set([`order:${order.order_id}`]),
      items: new Set(items.map((item) => `item:${orderId}:${item.order_item_id}`)),
      payments: new Set(payments.map((payment) => `payment:${orderId}:${payment.payment_sequential}`)),
      sellers: new Set(unique(items.map((item) => item.seller_id)).map((id) => `seller:${id}`))
    };
  }
}

module.exports = { DataRepository };

