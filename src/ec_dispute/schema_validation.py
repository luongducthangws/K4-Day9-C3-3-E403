from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


class OutputSchemaValidator:
    """Strict README output-schema gate backed by JSON Schema Draft 2020-12."""

    def __init__(self, schema_path: Path | None = None) -> None:
        if schema_path is None:
            schema_path = (
                Path(__file__).resolve().parents[2]
                / "schemas"
                / "output.schema.json"
            )
        with schema_path.open("r", encoding="utf-8") as handle:
            self.schema = json.load(handle)
        Draft202012Validator.check_schema(self.schema)
        self.validator = Draft202012Validator(self.schema)

    def validate(self, output: dict[str, Any]) -> list[str]:
        errors = []
        for error in sorted(
            self.validator.iter_errors(output), key=lambda item: list(item.absolute_path)
        ):
            path = "$"
            for component in error.absolute_path:
                path += f"[{component}]" if isinstance(component, int) else f".{component}"
            errors.append(f"schema {path}: {error.message}")
        self._check_two_decimal_precision(output, "$", errors)
        return errors

    @classmethod
    def _check_two_decimal_precision(
        cls, value: Any, path: str, errors: list[str]
    ) -> None:
        if isinstance(value, bool):
            return
        if isinstance(value, (int, float)):
            decimal = Decimal(str(value))
            if decimal.as_tuple().exponent < -2:
                errors.append(f"schema {path}: number must have at most 2 decimals")
            return
        if isinstance(value, dict):
            for key, child in value.items():
                cls._check_two_decimal_precision(child, f"{path}.{key}", errors)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                cls._check_two_decimal_precision(child, f"{path}[{index}]", errors)
