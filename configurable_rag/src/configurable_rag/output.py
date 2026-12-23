from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .adapters.common import optional
from .errors import ConfigurationError, IntegrationError
from .models import parse_json

CITATION = re.compile(r"\[\s*S\d+(?:\s*[,;]\s*S\d+)*\s*\]")


def cited_ids(text: str) -> set[str]:
    """Source IDs in [S1], [S1][S2] or [S1, S2] form."""
    return {identity for group in CITATION.findall(text) for identity in re.findall(r"S\d+", group)}


def load_schema(path: Path) -> dict[str, Any]:
    schema = json.loads(path.read_text(encoding="utf-8"))

    # External refs can cause network access. Keep schemas self-contained.
    def inspect(value: Any) -> None:
        if isinstance(value, dict):
            if any(key in value and not str(value[key]).startswith("#") for key in ("$ref", "$dynamicRef")):
                raise ConfigurationError("Only local JSON Schema references are allowed")
            for child in value.values():
                inspect(child)
        elif isinstance(value, list):
            for child in value:
                inspect(child)

    inspect(schema)
    validator = optional("jsonschema", "structured")
    try:
        validator.Draft202012Validator.check_schema(schema)
    except validator.SchemaError:
        raise ConfigurationError("Invalid JSON Schema") from None
    if schema.get("type") != "object":
        raise ConfigurationError("Answer schema must describe a JSON object")
    return schema


def validate_output(text: str, schema: dict[str, Any]) -> dict[str, Any]:
    result = parse_json(text)
    validator = optional("jsonschema", "structured")
    errors = list(validator.Draft202012Validator(schema).iter_errors(result))
    if errors:
        raise IntegrationError("Generated answer does not satisfy configured JSON Schema")
    return result
