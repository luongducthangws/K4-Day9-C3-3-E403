from __future__ import annotations

import argparse
import json
import platform
import sys
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from typing import Any

from .constants import DEFAULT_MODEL_ID, MODEL_SPECS
from .data_store import OlistDataStore
from .graph import InvestigationGraph
from .ollama_client import OllamaPolicyClient
from .trace import TraceWriter


def _load_cases(input_dir: Path) -> list[dict[str, Any]]:
    paths = sorted(input_dir.glob("EC_*.json"))
    if len(paths) != 50:
        raise ValueError(f"Expected 50 input cases, found {len(paths)}")
    cases = []
    for path in paths:
        with path.open("r", encoding="utf-8") as handle:
            case = json.load(handle)
        if path.stem != case.get("case_id"):
            raise ValueError(f"Filename/case_id mismatch in {path}")
        cases.append(case)
    return cases


def run_pipeline(
    project_root: Path,
    model_id: str | None = None,
    ollama_host: str = "http://127.0.0.1:11434",
    workers: int = 1,
) -> dict[str, Any]:
    if not 1 <= workers <= 8:
        raise ValueError("workers must be between 1 and 8")
    model_spec = None
    if model_id is not None:
        model_spec = MODEL_SPECS.get(model_id)
        if model_spec is None:
            supported = ", ".join(sorted(MODEL_SPECS))
            raise ValueError(
                f"Unsupported or undeclared model {model_id!r}; supported: {supported}"
            )
        if model_spec["parameter_size_billion"] > 10:
            raise ValueError(f"Model exceeds the 10B limit: {model_id}")
    input_dir = project_root / "input"
    output_dir = project_root / "output"
    logging_dir = project_root / "logging"
    output_dir.mkdir(parents=True, exist_ok=True)
    logging_dir.mkdir(parents=True, exist_ok=True)

    cases = _load_cases(input_dir)
    store = OlistDataStore(project_root / "data")
    run_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)
    outputs: list[dict[str, Any]] = []
    usage_records: list[dict[str, Any]] = []

    for old_output in output_dir.glob("EC_*.json"):
        old_output.unlink()

    with TraceWriter(logging_dir / "trace.jsonl", run_id) as trace:
        def process_case(
            case: dict[str, Any],
        ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
            # Each concurrent case owns its graph/client state. The immutable
            # data store and lock-protected trace writer are safely shared.
            model_client = (
                OllamaPolicyClient(model_id=model_id, host=ollama_host)
                if model_id
                else None
            )
            graph = InvestigationGraph(store, trace, model_client=model_client)
            output = graph.invoke(case)
            return output, graph.policy_agent.usage_records

        with ThreadPoolExecutor(max_workers=workers) as executor:
            results = executor.map(process_case, cases)
            for case, (output, case_usage) in zip(cases, results):
                usage_records.extend(case_usage)
                outputs.append(output)

        # Write in case-id order so artifacts remain deterministic even though
        # model calls and trace events finish out of order.
        for case, output in zip(cases, outputs):
            output_path = output_dir / f"{case['case_id']}.json"
            with output_path.open("w", encoding="utf-8") as handle:
                json.dump(output, handle, ensure_ascii=False, indent=2)
                handle.write("\n")

    finished_at = datetime.now(timezone.utc)
    issue_counts = Counter(
        output["case_assessment"]["primary_issue"] for output in outputs
    )
    model_metadata = (
        {
            "id": model_id,
            "display_name": model_spec["display_name"],
            "type": "local_llm_via_ollama",
            "parameter_size_billion": model_spec["parameter_size_billion"],
            "under_10_billion_parameters": (
                model_spec["parameter_size_billion"] <= 10
            ),
            "llm_used": True,
            "api_key_required": False,
            "call_count": len(usage_records),
            "guardrail_matches": sum(
                1 for record in usage_records if record["guardrail_match"]
            ),
            "prompt_eval_tokens": sum(
                record["metrics"].get("prompt_eval_count") or 0
                for record in usage_records
            ),
            "generated_tokens": sum(
                record["metrics"].get("eval_count") or 0
                for record in usage_records
            ),
        }
        if model_id
        else {
            "id": "EC_POLICY_V2_DETERMINISTIC",
            "type": "rule_based_policy_engine",
            "parameter_size_billion": 0.0,
            "under_10_billion_parameters": True,
            "llm_used": False,
        }
    )
    metadata = {
        "run_id": run_id,
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "case_count": len(outputs),
        "model": model_metadata,
        "framework": {"name": "LangGraph", "version": version("langgraph")},
        "runtime": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "workers": workers,
        },
        "primary_issue_counts": dict(sorted(issue_counts.items())),
    }
    with (logging_dir / "metadata.json").open("w", encoding="utf-8") as handle:
        json.dump(metadata, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description="Run all 50 Olist dispute cases")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="repository root containing data/, input/, output/, and logging/",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL_ID,
        help=f"Ollama model ID (default: {DEFAULT_MODEL_ID})",
    )
    parser.add_argument(
        "--ollama-host",
        default="http://127.0.0.1:11434",
        help="local Ollama REST endpoint",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="number of cases to process concurrently (1-8)",
    )
    args = parser.parse_args()
    try:
        metadata = run_pipeline(
            args.project_root.resolve(),
            model_id=args.model,
            ollama_host=args.ollama_host,
            workers=args.workers,
        )
    except Exception as exc:
        print(f"Pipeline failed: {exc}", file=sys.stderr)
        raise
    print(
        f"Processed {metadata['case_count']} cases; "
        f"run_id={metadata['run_id']}"
    )


if __name__ == "__main__":
    main()
