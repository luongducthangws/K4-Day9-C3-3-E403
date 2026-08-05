import json
import glob
import os

required_keys = [
    'case_id', 'case_assessment', 'affected_entities', 'customer_context', 
    'product_context', 'delivery_analysis', 'payment_reconciliation', 
    'root_cause_analysis', 'evidence_ids', 'financial_resolution', 'resolution_actions'
]

valid_primary = [
    'canceled_order_paid', 'unavailable_order_paid', 'late_delivery_seller', 
    'late_delivery_logistics', 'valid_split_payment', 'unsupported_late_claim'
]

valid_secondary = [
    'multi_item_order', 'multi_seller_order', 'split_payment', 'repeat_customer', 'multiple_categories'
]

files = sorted(glob.glob('output/EC_*.json'))
print(f"Checking {len(files)} output files...")

for f in files:
    with open(f, "r", encoding="utf-8") as fp:
        d = json.load(fp)

    for k in required_keys:
        if k not in d:
            print(f"Error in {f}: missing key '{k}'")

    ca = d['case_assessment']
    p_issue = ca['primary_issue']
    if p_issue not in valid_primary:
        print(f"Error in {f}: invalid primary_issue '{p_issue}'")

    c_status = ca['case_status']
    if c_status not in ['action_required', 'no_action']:
        print(f"Error in {f}: invalid case_status '{c_status}'")

    conf = ca['confidence']
    if not (0.0 <= conf <= 1.0):
        print(f"Error in {f}: invalid confidence '{conf}'")

    sec = ca['secondary_issues']
    indices = [valid_secondary.index(s) for s in sec if s in valid_secondary]
    if indices != sorted(indices):
        print(f"Error in {f}: secondary issues not in order: {sec}")

    # Check evidence format
    evs = d['evidence_ids']
    for ev in evs:
        prefix = ev.split(':')[0]
        if prefix not in ['order', 'item', 'payment', 'seller', 'policy']:
            print(f"Error in {f}: invalid evidence_id prefix '{ev}'")

    # Check limits
    if len(d['affected_entities']['order_ids']) > 5:
        print(f"Limit error in {f}: order_ids > 5")
    if len(d['affected_entities']['item_ids']) > 5:
        print(f"Limit error in {f}: item_ids > 5")
    if len(d['affected_entities']['seller_ids']) > 3:
        print(f"Limit error in {f}: seller_ids > 3")
    if len(d['affected_entities']['payment_ids']) > 5:
        print(f"Limit error in {f}: payment_ids > 5")
    if len(d['evidence_ids']) > 20:
        print(f"Limit error in {f}: evidence_ids > 20")
    if len(d['resolution_actions']) > 5:
        print(f"Limit error in {f}: resolution_actions > 5")

print("Validation script completed.")
