'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { parseCsv } = require('../src/lib/csv');
const { hoursBetween } = require('../src/lib/utils');
const { PolicyAgent } = require('../src/agents/policy_agent');

test('CSV parser handles commas, escaped quotes, and embedded newlines', () => {
  const rows = parseCsv('a,b\r\n1,"hello, ""world""\nnext"\r\n');
  assert.deepEqual(rows, [['a', 'b'], ['1', 'hello, "world"\nnext']]);
});

test('hour differences are rounded to two decimals', () => {
  assert.equal(hoursBetween('2018-03-31 15:23:33', '2018-03-28 00:00:00'), 87.39);
  assert.equal(hoursBetween('', '2018-03-28 00:00:00'), null);
});

test('policy priority chooses canceled paid before other conditions', () => {
  const policy = new PolicyAgent().execute({
    order: { order_id: 'x', order_status: 'canceled' },
    customerContext: { related_order_ids: [] },
    orderProduct: { item_count: 2, seller_count: 1, category_count: 1 },
    payment: { payment_total_brl: 10, payment_count: 2, reconciled: true, freight_total_brl: 2 },
    delivery: { delivery_variance_hours: 12, late_handoff_seller_ids: ['s'] }
  });
  assert.equal(policy.primary_issue, 'canceled_order_paid');
  assert.equal(policy.recommended_refund_brl, 10);
  assert.deepEqual(policy.resolution_actions, [
    'issue_full_refund',
    'verify_refund_completion',
    'verify_payment_allocation'
  ]);
});

