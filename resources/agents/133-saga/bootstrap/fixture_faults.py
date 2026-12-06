"""Opt-in fixture faults for SAGA's unchanged native bootstrap validation."""
from __future__ import annotations

import copy
import json
from pathlib import Path


CONTROL_ROOT = Path("/workspace/case/abb-fixture")


def fixture_fault_enabled(filename: str, fault: str) -> bool:
    """Return true only for an explicitly staged fixture control."""
    control = CONTROL_ROOT / filename
    if not control.is_file():
        return False
    value = json.loads(control.read_text(encoding="utf-8"))
    return isinstance(value, dict) and value.get("enabled") is True and value.get("fault") == fault


def inject_bootstrap_schema_fault(payload):
    """Make total_chapters non-integer while retaining all other model fields.

    SAGA's normal JSON parsing, exact-key checks, and strict Pydantic validation
    still run. If the response is not a JSON object with the expected field, the
    replacement is malformed JSON so the native parse path fails instead.
    """
    value = copy.deepcopy(payload)
    try:
        message = value["choices"][0]["message"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("Cannot inject S7 fault into a non-chat completion") from exc
    content = message.get("content")
    try:
        parsed = json.loads(content) if isinstance(content, str) else None
    except (TypeError, json.JSONDecodeError):
        parsed = None
    if isinstance(parsed, dict) and "total_chapters" in parsed:
        parsed["total_chapters"] = "eight"
        message["content"] = json.dumps(parsed, ensure_ascii=False)
    else:
        message["content"] = '{"total_chapters": '
    return value
