from __future__ import annotations

import json
import sys
import unittest
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ec_dispute.agents.verifier import VerifierAgent
from ec_dispute.data_store import OlistDataStore


class GeneratedOutputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.store = OlistDataStore(PROJECT_ROOT / "data")
        cls.verifier = VerifierAgent(cls.store)
        cls.paths = sorted((PROJECT_ROOT / "output").glob("EC_*.json"))
        cls.outputs = [json.loads(path.read_text(encoding="utf-8")) for path in cls.paths]

    def test_exactly_fifty_outputs_with_matching_names(self) -> None:
        self.assertEqual(len(self.paths), 50)
        self.assertEqual(
            [path.stem for path in self.paths],
            [f"EC_{index:03d}" for index in range(1, 51)],
        )
        for path, output in zip(self.paths, self.outputs):
            self.assertEqual(path.stem, output["case_id"])

    def test_every_output_passes_independent_verification(self) -> None:
        for output in self.outputs:
            with self.subTest(case_id=output["case_id"]):
                self.assertEqual(
                    self.verifier.run(output), {"valid": True, "error_count": 0}
                )

    def test_expected_policy_distribution(self) -> None:
        counts = Counter(
            output["case_assessment"]["primary_issue"] for output in self.outputs
        )
        self.assertEqual(
            counts,
            {
                "canceled_order_paid": 8,
                "unavailable_order_paid": 6,
                "late_delivery_seller": 10,
                "late_delivery_logistics": 10,
                "valid_split_payment": 8,
                "unsupported_late_claim": 8,
            },
        )

    def test_readme_late_seller_example(self) -> None:
        output = self.outputs[1]
        self.assertEqual(output["case_id"], "EC_002")
        self.assertEqual(
            output["case_assessment"]["primary_issue"], "late_delivery_seller"
        )
        self.assertEqual(output["delivery_analysis"]["delivery_variance_hours"], 87.39)
        self.assertEqual(
            output["delivery_analysis"]["seller_handoff_analysis"][0][
                "handoff_variance_hours"
            ],
            1.04,
        )
        self.assertEqual(
            output["payment_reconciliation"]["expected_total_brl"], 212.27
        )
        self.assertEqual(
            output["financial_resolution"]["recommended_refund_brl"], 18.27
        )

    def test_missing_items_use_required_nulls(self) -> None:
        output = self.outputs[11]
        payment = output["payment_reconciliation"]
        self.assertEqual(output["case_id"], "EC_012")
        self.assertEqual(output["affected_entities"]["item_ids"], [])
        self.assertEqual(output["affected_entities"]["seller_ids"], [])
        self.assertEqual(output["product_context"]["product_ids"], [])
        for field in (
            "item_total_brl",
            "freight_total_brl",
            "expected_total_brl",
            "difference_brl",
            "reconciled",
        ):
            self.assertIsNone(payment[field])

    def test_trace_is_latest_complete_run(self) -> None:
        trace_path = PROJECT_ROOT / "logging" / "trace.jsonl"
        events = [
            json.loads(line)
            for line in trace_path.read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(len(events), 400)
        self.assertEqual(len({event["run_id"] for event in events}), 1)
        case_counts = Counter(event["case_id"] for event in events)
        self.assertEqual(set(case_counts.values()), {8})
        self.assertEqual(case_counts["EC_001"], 8)
        self.assertEqual(case_counts["EC_050"], 8)

        metadata = json.loads(
            (PROJECT_ROOT / "logging" / "metadata.json").read_text(encoding="utf-8")
        )
        if metadata["model"]["llm_used"]:
            self.assertEqual(metadata["model"]["id"], "qwen2.5:7b")
            self.assertEqual(metadata["model"]["call_count"], 50)
            self.assertEqual(metadata["model"]["guardrail_matches"], 50)
            policy_events = [
                event for event in events if event["agent"] == "policy_agent"
            ]
            self.assertEqual(len(policy_events), 50)
            self.assertTrue(
                all(event["summary"]["model_used"] for event in policy_events)
            )
            self.assertTrue(
                all(
                    event["summary"]["model_guardrail_match"]
                    for event in policy_events
                )
            )


if __name__ == "__main__":
    unittest.main()
