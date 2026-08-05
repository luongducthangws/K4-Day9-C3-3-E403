'use strict';

class CustomerAgent {
  constructor(repository) {
    this.name = 'CustomerAgent';
    this.repository = repository;
  }

  execute({ order, customer, scope }) {
    const relatedOrders = scope.include_customer_history
      ? (this.repository.ordersByUniqueCustomer.get(customer.customer_unique_id) ?? [])
        .map((row) => row.order_id)
        .filter((orderId) => orderId !== order.order_id)
      : [];

    return {
      customer_unique_id: customer.customer_unique_id,
      related_order_ids: relatedOrders
    };
  }
}

module.exports = { CustomerAgent };

