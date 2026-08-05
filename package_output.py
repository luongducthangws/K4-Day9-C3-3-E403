from __future__ import annotations

import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ec_dispute.agents.verifier import VerifierAgent
from ec_dispute.data_store import OlistDataStore


def main() -> None:
    project_root = PROJECT_ROOT
    output_dir = project_root / "output"
    archive_path = project_root / "output.zip"
    expected_names = [f"EC_{index:03d}.json" for index in range(1, 51)]
    actual_paths = sorted(output_dir.glob("EC_*.json"))

    if [path.name for path in actual_paths] != expected_names:
        raise ValueError("output/ must contain exactly EC_001.json through EC_050.json")
    verifier = VerifierAgent(OlistDataStore(project_root / "data"))
    source_bytes: dict[str, bytes] = {}
    for path in actual_paths:
        source_bytes[path.name] = path.read_bytes()
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        if payload.get("case_id") != path.stem:
            raise ValueError(f"Filename/case_id mismatch: {path}")
        verifier.run(payload)

    with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as archive:
        for path in actual_paths:
            archive.write(path, arcname=path.name)

    with ZipFile(archive_path, "r") as archive:
        if archive.namelist() != expected_names:
            raise ValueError("ZIP content verification failed")
        bad_file = archive.testzip()
        if bad_file is not None:
            raise ValueError(f"Corrupt ZIP member: {bad_file}")
        byte_mismatches = [
            name for name in expected_names if archive.read(name) != source_bytes[name]
        ]
        if byte_mismatches:
            raise ValueError(f"ZIP/source byte mismatch: {byte_mismatches}")

    print(
        f"Created {archive_path} with {len(expected_names)} "
        "schema-valid, byte-matched JSON files"
    )


if __name__ == "__main__":
    main()
