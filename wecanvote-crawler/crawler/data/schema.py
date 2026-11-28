"""Municipal crawl schema utilities."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any


def load_schema(path: Path) -> dict:
    """Load the municipal-crawl-schema.json JSON Schema."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_empty_scaffold(schema: dict) -> dict:
    """Build an empty scaffold dict matching the schema's top-level properties.

    For each top-level property:
      - object -> nested dict with sub-properties defaulted
      - array -> empty list
      - string -> None
      - boolean -> False
    Sub-objects with 'available' or 'active' required fields get those set to False.
    """
    return _build_scaffold_from_properties(schema.get("properties", {}))


def _build_scaffold_from_properties(properties: dict) -> dict:
    result = {}
    for key, prop in properties.items():
        result[key] = _default_for_prop(prop)
    return result


def _default_for_prop(prop: dict) -> Any:
    ptype = prop.get("type", "object")
    # Handle type arrays like ["string", "null"]
    if isinstance(ptype, list):
        ptype = next((t for t in ptype if t != "null"), "string")

    if ptype == "object":
        sub_props = prop.get("properties", {})
        if sub_props:
            obj = {}
            for k, v in sub_props.items():
                obj[k] = _default_for_prop(v)
            return obj
        return {}
    elif ptype == "array":
        return []
    elif ptype == "boolean":
        return False
    elif ptype == "integer":
        return None
    elif ptype == "number":
        return None
    else:
        # string, etc.
        return None


def validate_result(result: dict, schema: dict) -> list[str]:
    """Validate a crawl result against the schema. Returns list of error messages."""
    try:
        import jsonschema
        validator = jsonschema.Draft202012Validator(schema)
        return [e.message for e in validator.iter_errors(result)]
    except ImportError:
        return ["jsonschema not installed; validation skipped"]
