'use strict';

const { roundMoney } = require('../lib/utils');

const POLICY = Object.freeze({
  canceled_order_paid: {
    cause: 'ORDER_CANCELED_AFTER_PAYMENT',
    action: 'issue_full_refund',
    partyType: 'platform',
    partyId: 'OLIST_PLATFORM'
  },
  unavailable_order_paid: {
    cause: 'ORDER_UNAVAILABLE_AFTER_PAYMENT',
    action: 'issue_full_refund',
    partyType: 'platform',
    partyId: 'OLIST_PLATFORM'
  },
  late_delivery_seller: {
    cause: 'SELLER_HANDOFF_AFTER_LIMIT',
    action: 'refund_freight',
    partyType: 'seller'
  },
  late_delivery_logistics: {
    cause: 'CARRIER_DELIVERED_AFTER_ESTIMATE',
    action: 'refund_freight',
    partyType: 'logistics_provider',
    partyId: 'LOGISTICS_PROVIDER'
  },
  valid_split_payment: {
    cause: 'MULTIPLE_PAYMENTS_RECONCILED',
    action: 'explain_valid_split_payment'
  },
  unsupported_late_claim: {
    cause: 'DELIVERY_WITHIN_ESTIMATE',
    action: 'reject_late_refund'
  }
});

class PolicyAgent {
  constructor() {
    this.name = 'PolicyAgent';
  }

  execute({ order, customerContext, orderProduct, payment, delivery }) {
    const paid = payment.payment_total_brl > 0;
    const isLate = delivery.delivery_variance_hours !== null && delivery.delivery_variance_hours > 0;
    let primaryIssue;

    if (order.order_status === 'canceled' && paid) {
      primaryIssue = 'canceled_order_paid';
    } else if (order.order_status === 'unavailable' && paid) {
      primaryIssue = 'unavailable_order_paid';
    } else if (isLate && delivery.late_handoff_seller_ids.length > 0) {
      primaryIssue = 'late_delivery_seller';
    } else if (isLate && delivery.late_handoff_seller_ids.length === 0) {
      primaryIssue = 'late_delivery_logistics';
    } else if (payment.payment_count >= 2 && payment.reconciled === true) {
      primaryIssue = 'valid_split_payment';
    } else if (delivery.delivery_variance_hours !== null
      && delivery.delivery_variance_hours <= 0
      && payment.reconciled === true) {
      primaryIssue = 'unsupported_late_claim';
    } else {
      throw new Error(`No EC_POLICY_V2 rule matched order ${order.order_id}`);
    }

    const secondaryIssues = [];
    if (orderProduct.item_count >= 2) secondaryIssues.push('multi_item_order');
    if (orderProduct.seller_count >= 2) secondaryIssues.push('multi_seller_order');
    if (payment.payment_count >= 2) secondaryIssues.push('split_payment');
    if (customerContext.related_order_ids.length > 0) secondaryIssues.push('repeat_customer');
    if (orderProduct.category_count >= 2) secondaryIssues.push('multiple_categories');

    const definition = POLICY[primaryIssue];
    const responsibleParties = [];
    if (primaryIssue === 'late_delivery_seller') {
      responsibleParties.push(...delivery.late_handoff_seller_ids.map((sellerId) => ({
        party_type: 'seller',
        party_id: sellerId
      })));
    } else if (definition.partyType) {
      responsibleParties.push({ party_type: definition.partyType, party_id: definition.partyId });
    }

    const refundable = primaryIssue === 'canceled_order_paid' || primaryIssue === 'unavailable_order_paid'
      ? payment.payment_total_brl
      : (primaryIssue.startsWith('late_delivery_') ? payment.freight_total_brl : 0);

    const actions = [definition.action];
    if (primaryIssue === 'late_delivery_seller') actions.push('review_seller_handoff');
    if (primaryIssue === 'late_delivery_logistics') actions.push('review_carrier_delay');
    if (primaryIssue === 'canceled_order_paid' || primaryIssue === 'unavailable_order_paid') {
      actions.push('verify_refund_completion');
    }
    if (secondaryIssues.includes('multi_seller_order')) actions.push('coordinate_multi_seller_case');
    if (secondaryIssues.includes('split_payment') && primaryIssue !== 'valid_split_payment') {
      actions.push('verify_payment_allocation');
    }

    return {
      primary_issue: primaryIssue,
      secondary_issues: secondaryIssues,
      case_status: refundable > 0 ? 'action_required' : 'no_action',
      confidence: 0.99,
      root_cause: definition.cause,
      responsible_parties: responsibleParties,
      recommended_refund_brl: roundMoney(refundable),
      resolution_actions: actions
    };
  }
}

module.exports = { PolicyAgent, POLICY };

