'use strict';

const { asNumber, roundMoney, unique } = require('../lib/utils');

class PaymentAgent {
  constructor() {
    this.name = 'PaymentAgent';
  }

  execute({ order, items, payments }) {
    const itemTotal = roundMoney(items.reduce((sum, item) => sum + asNumber(item.price), 0));
    const freightTotal = roundMoney(items.reduce((sum, item) => sum + asNumber(item.freight_value), 0));
    const paymentTotal = roundMoney(payments.reduce((sum, payment) => sum + asNumber(payment.payment_value), 0));
    const hasItems = items.length > 0;
    const expectedTotal = hasItems ? roundMoney(itemTotal + freightTotal) : null;
    const difference = hasItems ? roundMoney(paymentTotal - expectedTotal) : null;

    return {
      currency: 'BRL',
      item_total_brl: itemTotal,
      freight_total_brl: freightTotal,
      expected_total_brl: expectedTotal,
      payment_total_brl: paymentTotal,
      difference_brl: difference,
      reconciled: hasItems ? Math.abs(difference) <= 0.10 : null,
      payment_types: unique(payments.map((payment) => payment.payment_type)),
      payment_ids: payments.map((payment) => `${order.order_id}:${payment.payment_sequential}`),
      payment_count: payments.length
    };
  }
}

module.exports = { PaymentAgent };

