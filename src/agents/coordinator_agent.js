'use strict';

const { LIMITS, POLICY_VERSION } = require('../config');
const { CustomerAgent } = require('./customer_agent');
const { OrderProductAgent } = require('./order_product_agent');
const { PaymentAgent } = require('./payment_agent');
const { DeliveryAgent } = require('./delivery_agent');
const { PolicyAgent } = require('./policy_agent');
const { VerifierAgent } = require('./verifier_agent');

class CoordinatorAgent {
  constructor(repository, trace) {
    this.name = 'CoordinatorAgent';
    this.repository = repository;
    this.trace = trace;
    this.customerAgent = new CustomerAgent(repository);
    this.orderProductAgent = new OrderProductAgent(repository);
    this.paymentAgent = new PaymentAgent();
    this.deliveryAgent = new DeliveryAgent();
    this.policyAgent = new PolicyAgent();
    this.verifierAgent = new VerifierAgent(repository);
  }

  runAgent(caseId, agent, input, summarize) {
    const started = process.hrtime.bigint();
    const result = agent.execute(input);
    const durationMs = Number(process.hrtime.bigint() - started) / 1_000_000;
    this.trace.record({
      case_id: caseId,
      agent: agent.name,
      event: 'handoff_completed',
      status: 'success',
      duration_ms: Number(durationMs.toFixed(3)),
      output_summary: summarize(result)
    });
    return result;
  }

  investigate(input) {
    if (input.policy_version !== POLICY_VERSION) {
      throw new Error(`Expected ${POLICY_VERSION}, got ${input.policy_version}`);
    }
    const orderId = input.customer_request.claimed_order_id;
    const bundle = this.repository.getOrderBundle(orderId);
    const common = { ...bundle, scope: input.investigation_scope };

    this.trace.record({
      case_id: input.case_id,
      agent: this.name,
      event: 'case_started',
      status: 'running',
      order_id: orderId,
      policy_version: input.policy_version
    });

    const customer = this.runAgent(input.case_id, this.customerAgent, common, (value) => ({
      customer_unique_id: value.customer_unique_id,
      related_order_count: value.related_order_ids.length
    }));
    const orderProduct = this.runAgent(input.case_id, this.orderProductAgent, common, (value) => ({
      item_count: value.item_count,
      seller_count: value.seller_count,
      category_count: value.category_count
    }));
    const payment = this.runAgent(input.case_id, this.paymentAgent, bundle, (value) => ({
      payment_count: value.payment_count,
      payment_total_brl: value.payment_total_brl,
      reconciled: value.reconciled
    }));
    const delivery = this.runAgent(input.case_id, this.deliveryAgent, bundle, (value) => ({
      delivery_variance_hours: value.delivery_variance_hours,
      late_handoff_seller_ids: value.late_handoff_seller_ids
    }));
    const policy = this.runAgent(input.case_id, this.policyAgent, {
      order: bundle.order,
      customerContext: customer,
      orderProduct,
      payment,
      delivery
    }, (value) => ({
      primary_issue: value.primary_issue,
      refund_brl: value.recommended_refund_brl,
      root_cause: value.root_cause
    }));

    const responsibleSellerIds = policy.responsible_parties
      .filter((party) => party.party_type === 'seller')
      .map((party) => party.party_id)
      .slice(0, LIMITS.sellerIds);
    const evidenceIds = [
      `order:${orderId}`,
      ...bundle.items.slice(0, LIMITS.itemIds).map((item) => `item:${orderId}:${item.order_item_id}`),
      ...bundle.payments.slice(0, LIMITS.paymentIds).map((row) => `payment:${orderId}:${row.payment_sequential}`),
      ...responsibleSellerIds.map((sellerId) => `seller:${sellerId}`),
      `policy:${policy.root_cause}`
    ].slice(0, LIMITS.evidenceIds);

    const output = {
      case_id: input.case_id,
      case_assessment: {
        primary_issue: policy.primary_issue,
        secondary_issues: policy.secondary_issues,
        case_status: policy.case_status,
        confidence: policy.confidence
      },
      affected_entities: {
        order_ids: [orderId],
        item_ids: orderProduct.item_ids.slice(0, LIMITS.itemIds),
        seller_ids: orderProduct.seller_ids.slice(0, LIMITS.sellerIds),
        payment_ids: payment.payment_ids.slice(0, LIMITS.paymentIds)
      },
      customer_context: {
        customer_unique_id: customer.customer_unique_id,
        related_order_ids: customer.related_order_ids.slice(0, LIMITS.relatedOrderIds)
      },
      product_context: {
        product_ids: orderProduct.product_ids.slice(0, LIMITS.productIds),
        category_names: orderProduct.category_names.slice(0, LIMITS.categoryNames)
      },
      delivery_analysis: delivery,
      payment_reconciliation: {
        currency: payment.currency,
        item_total_brl: payment.item_total_brl,
        freight_total_brl: payment.freight_total_brl,
        expected_total_brl: payment.expected_total_brl,
        payment_total_brl: payment.payment_total_brl,
        difference_brl: payment.difference_brl,
        reconciled: payment.reconciled,
        payment_types: payment.payment_types
      },
      root_cause_analysis: {
        ranked_causes: [{ cause_code: policy.root_cause, rank: 1 }],
        responsible_parties: policy.responsible_parties.slice(0, LIMITS.responsibleParties)
      },
      evidence_ids: evidenceIds,
      financial_resolution: {
        currency: 'BRL',
        recommended_refund_brl: policy.recommended_refund_brl
      },
      resolution_actions: policy.resolution_actions.slice(0, LIMITS.resolutionActions)
    };

    const verification = this.runAgent(input.case_id, this.verifierAgent, { input, output }, (value) => value);
    this.trace.record({
      case_id: input.case_id,
      agent: this.name,
      event: 'case_completed',
      status: 'success',
      primary_issue: output.case_assessment.primary_issue,
      verification
    });
    return output;
  }
}

module.exports = { CoordinatorAgent };

