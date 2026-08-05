'use strict';

const { unique } = require('../lib/utils');

class OrderProductAgent {
  constructor(repository) {
    this.name = 'OrderProductAgent';
    this.repository = repository;
  }

  execute({ order, items, scope }) {
    const productIds = unique(items.map((item) => item.product_id));
    const categoryNames = scope.include_product_context
      ? unique(productIds
        .map((id) => this.repository.productById.get(id)?.product_category_name)
        .filter(Boolean))
      : [];
    const sellerIds = unique(items.map((item) => item.seller_id));

    for (const sellerId of sellerIds) {
      if (!this.repository.sellerById.has(sellerId)) {
        throw new Error(`Seller not found: ${sellerId}`);
      }
    }

    return {
      order_id: order.order_id,
      order_status: order.order_status,
      item_ids: items.map((item) => `${order.order_id}:${item.order_item_id}`),
      seller_ids: sellerIds,
      product_ids: scope.include_product_context ? productIds : [],
      category_names: categoryNames,
      item_count: items.length,
      seller_count: sellerIds.length,
      category_count: categoryNames.length
    };
  }
}

module.exports = { OrderProductAgent };

