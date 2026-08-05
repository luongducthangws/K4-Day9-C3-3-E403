'use strict';

const { hoursBetween, unique } = require('../lib/utils');

class DeliveryAgent {
  constructor() {
    this.name = 'DeliveryAgent';
  }

  execute({ order, items }) {
    const sellerIds = unique(items.map((item) => item.seller_id));
    const sellerHandoffAnalysis = sellerIds.map((sellerId) => {
      const limits = items
        .filter((item) => item.seller_id === sellerId && item.shipping_limit_date)
        .map((item) => item.shipping_limit_date)
        .sort();
      const shippingLimit = limits[0] ?? null;
      const variance = hoursBetween(order.order_delivered_carrier_date, shippingLimit);
      return {
        seller_id: sellerId,
        shipping_limit_at: shippingLimit,
        handoff_variance_hours: variance,
        late_handoff: variance !== null && variance > 0
      };
    });

    return {
      delivered_at: order.order_delivered_customer_date || null,
      estimated_delivery_at: order.order_estimated_delivery_date || null,
      carrier_handoff_at: order.order_delivered_carrier_date || null,
      delivery_variance_hours: hoursBetween(
        order.order_delivered_customer_date,
        order.order_estimated_delivery_date
      ),
      seller_handoff_analysis: sellerHandoffAnalysis,
      late_handoff_seller_ids: sellerHandoffAnalysis
        .filter((row) => row.late_handoff)
        .map((row) => row.seller_id)
    };
  }
}

module.exports = { DeliveryAgent };

