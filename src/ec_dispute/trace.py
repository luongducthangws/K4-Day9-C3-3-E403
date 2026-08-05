from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class TraceWriter:
    """JSONL event writer. Opening a run always replaces the previous trace."""

    def __init__(self, path: Path, run_id: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._handle = path.open("w", encoding="utf-8")
        self._lock = threading.Lock()
        self.run_id = run_id

    def record(
        self,
        case_id: str,
        agent: str,
        event: str,
        handoff_from: str,
        handoff_to: str,
        summary: dict[str, Any],
    ) -> None:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "run_id": self.run_id,
            "case_id": case_id,
            "agent": agent,
            "event": event,
            "handoff_from": handoff_from,
            "handoff_to": handoff_to,
            "summary": summary,
        }
        # A complete JSONL record must be written atomically when cases run in
        # parallel. The lock also keeps flush ordering consistent with writes.
        with self._lock:
            self._handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self._handle.flush()

    def close(self) -> None:
        self._handle.close()

    def __enter__(self) -> "TraceWriter":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
