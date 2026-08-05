from __future__ import annotations

import json
import time
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from .constants import PRIMARY_ISSUES


class OllamaPolicyClient:
    """Minimal Ollama REST client for a constrained policy classification."""

    def __init__(
        self,
        model_id: str,
        host: str = "http://127.0.0.1:11434",
        timeout_seconds: int = 180,
    ) -> None:
        self.model_id = model_id
        self.host = host.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def classify(
        self, facts: dict[str, Any], required_primary_issue: str
    ) -> dict[str, Any]:
        schema = {
            "type": "object",
            "properties": {
                "primary_issue": {
                    "type": "string",
                    "enum": [required_primary_issue],
                },
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                "reason": {"type": "string"},
            },
            "required": ["primary_issue", "confidence", "reason"],
            "additionalProperties": False,
        }
        system_prompt = """You are the LLM Policy Auditor for Olist dispute cases.
The input contains priority_rule_matches already computed from verified source facts.
The deterministic policy engine also provides required_primary_issue, which is the
LOWEST-ranked rule whose matches value is true. Audit the rule list and echo exactly
that required_primary_issue. Never replace it with a later true rule.
Confidence must be a decimal from 0.0 to 1.0, never a percentage.
Use only the provided facts. Do not calculate money, invent evidence, or add another taxonomy.
Return only JSON matching the required schema."""
        payload = {
            "model": self.model_id,
            "stream": False,
            "format": schema,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": "Classify these verified facts:\n"
                    + json.dumps(facts, ensure_ascii=False, sort_keys=True),
                },
            ],
            "options": {
                "temperature": 0,
                "seed": 42,
                "num_predict": 160,
            },
        }
        request = Request(
            f"{self.host}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        started = time.perf_counter()
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                raw_response = json.loads(response.read().decode("utf-8"))
        except URLError as exc:
            raise RuntimeError(
                f"Cannot reach Ollama at {self.host}; start the local service first"
            ) from exc

        content = raw_response.get("message", {}).get("content", "")
        try:
            decision = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Ollama returned invalid JSON: {content!r}") from exc

        if decision.get("primary_issue") not in PRIMARY_ISSUES:
            raise ValueError(f"Ollama returned invalid taxonomy: {decision!r}")
        if decision["primary_issue"] != required_primary_issue:
            raise ValueError(
                "Ollama audit did not confirm required primary issue: "
                f"{decision!r}"
            )
        if (
            not isinstance(decision.get("confidence"), (int, float))
            or not 0 <= decision["confidence"] <= 1
        ):
            raise ValueError(f"Ollama returned invalid confidence: {decision!r}")
        if not isinstance(decision.get("reason"), str):
            raise ValueError(f"Ollama returned invalid reason: {decision!r}")

        decision["metrics"] = {
            "wall_time_ms": round((time.perf_counter() - started) * 1000, 2),
            "total_duration_ns": raw_response.get("total_duration"),
            "load_duration_ns": raw_response.get("load_duration"),
            "prompt_eval_count": raw_response.get("prompt_eval_count"),
            "eval_count": raw_response.get("eval_count"),
        }
        return decision
