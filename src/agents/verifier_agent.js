'use strict';

const { LIMITS, POLICY_VERSION } = require('../config');
const { assert } = require('../lib/utils');
const { POLICY } = require('./policy_agent');

const ALLOWED_SECONDARY = [
  'multi_item_order',
  'multi_seller_order',
  'split_payment',
  'repeat_customer',
  'multiple_categories'
];

class VerifierAgent {
  constructor(repository) {
    this.name = 'VerifierAgent';
    this.repository = repository;
  }

  execute({ input, output }) {
    const orderId = input.customer_request.claimed_order_id;
    const known = this.repository.getKnownEvidenceSets(orderId);
    assert(input.policy_version === POLICY_VERSION, `Unsupported policy: ${input.policy_version}`);
    assert(output.case_id === input.case_id, 'case_id mismatch');
    assert(output.affected_entities.order_ids.length <= LIMITS.orderIds, 'Too many order IDs');
    assert(output.affected_entities.item_ids.length <= LIMITS.itemIds, 'Too many item IDs');
    assert(output.affected_entities.seller_ids.length <= LIMITS.sellerIds, 'Too many seller IDs');
    assert(output.affected_entities.payment_ids.length <= LIMITS.paymentIds, 'Too many payment IDs');
    assert(output.customer_context.related_order_ids.length <= LIMITS.relatedOrderIds, 'Too many related orders');
    assert(output.product_context.product_ids.length <= LIMITS.productIds, 'Too many products');
    assert(output.product_context.category_names.length <= LIMITS.categoryNames, 'Too many categories');
    assert(output.root_cause_analysis.ranked_causes.length <= LIMITS.rootCauses, 'Too many root causes');
    assert(output.root_cause_analysis.responsible_parties.length <= LIMITS.responsibleParties, 'Too many parties');
    assert(output.evidence_ids.length <= LIMITS.evidenceIds, 'Too much evidence');
    assert(output.resolution_actions.length <= LIMITS.resolutionActions, 'Too many actions');
    assert(output.case_assessment.confidence >= 0 && output.case_assessment.confidence <= 1, 'Invalid confidence');
    assert(['action_required', 'no_action'].includes(output.case_assessment.case_status), 'Invalid status');
    assert(POLICY[output.case_assessment.primary_issue], 'Invalid primary issue');

    const secondary = output.case_assessment.secondary_issues;
    assert(secondary.every((issue) => ALLOWED_SECONDARY.includes(issue)), 'Invalid secondary issue');
    assert(secondary.every((issue, index) => index === 0
      || ALLOWED_SECONDARY.indexOf(secondary[index - 1]) < ALLOWED_SECONDARY.indexOf(issue)),
    'Secondary issues are not in policy order');

    assert(output.affected_entities.order_ids.length === 1
      && output.affected_entities.order_ids[0] === orderId, 'Affected order must be the claimed order only');
    assert(!output.customer_context.related_order_ids.includes(orderId), 'Claimed order leaked into history');

    const cause = output.root_cause_analysis.ranked_causes[0]?.cause_code;
    assert(cause === POLICY[output.case_assessment.primary_issue].cause, 'Root cause mismatch');
    const policyEvidence = `policy:${cause}`;
    assert(output.evidence_ids.includes(`order:${orderId}`), 'Missing order evidence');
    assert(output.evidence_ids.includes(policyEvidence), 'Missing policy evidence');

    for (const evidence of output.evidence_ids) {
      const valid = known.orders.has(evidence)
        || known.items.has(evidence)
        || known.payments.has(evidence)
        || known.sellers.has(evidence)
        || evidence === policyEvidence;
      assert(valid, `False-positive evidence: ${evidence}`);
    }

    const refund = output.financial_resolution.recommended_refund_brl;
    assert((refund > 0) === (output.case_assessment.case_status === 'action_required'), 'Status/refund mismatch');
    assert(output.financial_resolution.currency === 'BRL', 'Invalid refund currency');
    assert(output.payment_reconciliation.currency === 'BRL', 'Invalid payment currency');
    if (output.affected_entities.item_ids.length === 0) {
      assert(output.payment_reconciliation.expected_total_brl === null, 'No-item expected total must be null');
      assert(output.payment_reconciliation.difference_brl === null, 'No-item difference must be null');
      assert(output.payment_reconciliation.reconciled === null, 'No-item reconciled must be null');
      assert(output.delivery_analysis.seller_handoff_analysis.length === 0, 'No-item handoff must be empty');
    }

    return { valid: true, evidence_count: output.evidence_ids.length };
  }
}

module.exports = { VerifierAgent };

