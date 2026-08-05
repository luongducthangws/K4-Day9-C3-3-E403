from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeAlias
from uuid import uuid4

JsonValue: TypeAlias = str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]


@dataclass(slots=True)
class TraceWriter:
    path: Path
    run_id: str = field(default_factory=lambda: uuid4().hex)
    sequence: int = 0

    def reset(self) -> None:
        self.path.write_text("", encoding="utf-8")

    def event(
        self,
        case_id: str,
        agent: str,
        event: str,
        output_summary: dict[str, JsonValue],
    ) -> None:
        self.sequence += 1
        record = {
            "run_id": self.run_id,
            "case_id": case_id,
            "sequence": self.sequence,
            "timestamp": datetime.now(UTC).isoformat(),
            "agent": agent,
            "event": event,
            "status": "success",
            "output_summary": output_summary,
        }
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
