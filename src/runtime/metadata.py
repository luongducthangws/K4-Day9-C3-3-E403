from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from src.agents.google_advisory import MODEL_NAME

PARAMETER_SIZE: Final = "8B"


def write_metadata(path: Path, case_count: int, llm_enabled: bool) -> None:
    metadata = {
        "model": {
            "name": MODEL_NAME,
            "parameter_size": PARAMETER_SIZE,
            "provider": "Groq",
            "enabled": llm_enabled,
        },
        "framework": {"name": "custom-python-multi-agent", "version": "0.1.0"},
        "runtime": {"language": "Python", "minimum_version": "3.11"},
        "policy_version": "EC_POLICY_V2",
        "case_count": case_count,
        "generated_at": datetime.now(UTC).isoformat(),
    }
    path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
