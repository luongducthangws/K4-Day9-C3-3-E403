import json
import glob
import os

files = sorted(glob.glob('output/EC_*.json'))
print(f"Total processed output files: {len(files)}")
print(f"{'Case ID':<10} | {'Primary Issue':<25} | {'Refund (BRL)':<12} | {'Status':<15}")
print("-" * 70)

for f in files:
    with open(f, "r", encoding="utf-8") as fp:
        d = json.load(fp)
    case_id = d.get('case_id')
    primary = d['case_assessment']['primary_issue']
    refund = d['financial_resolution']['recommended_refund_brl']
    status = d['case_assessment']['case_status']
    print(f"{case_id:<10} | {primary:<25} | {refund:<12} | {status:<15}")
