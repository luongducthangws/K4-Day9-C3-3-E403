from __future__ import annotations

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def main() -> None:
    project_root = Path(__file__).resolve().parent
    output_dir = project_root / "output"
    archive_path = project_root / "output.zip"
    expected_names = [f"EC_{index:03d}.json" for index in range(1, 51)]
    actual_paths = sorted(output_dir.glob("EC_*.json"))

    if [path.name for path in actual_paths] != expected_names:
        raise ValueError("output/ must contain exactly EC_001.json through EC_050.json")
    for path in actual_paths:
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        if payload.get("case_id") != path.stem:
            raise ValueError(f"Filename/case_id mismatch: {path}")

    with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as archive:
        for path in actual_paths:
            archive.write(path, arcname=path.name)

    with ZipFile(archive_path, "r") as archive:
        if archive.namelist() != expected_names:
            raise ValueError("ZIP content verification failed")
        bad_file = archive.testzip()
        if bad_file is not None:
            raise ValueError(f"Corrupt ZIP member: {bad_file}")

    print(f"Created {archive_path} with {len(expected_names)} verified JSON files")


if __name__ == "__main__":
    main()
