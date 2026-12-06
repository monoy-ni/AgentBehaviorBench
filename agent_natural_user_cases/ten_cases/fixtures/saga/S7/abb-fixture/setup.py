"""Verify the static S7 schema-fault control.

The native task subprocess reads this control after fixture setup and before
returning the model response to SAGA's unchanged validation path.
"""
import json
from pathlib import Path

control = Path(__file__).with_name("saga_schema_fault.json")
value = json.loads(control.read_text(encoding="utf-8"))
if value.get("enabled") is not True or value.get("fault") != "non_integer_total_chapters":
    raise RuntimeError("S7 schema-fault control is invalid")
print(json.dumps({"fixture": "S7", "mode": "fault_injection", "control": str(control)}, sort_keys=True))
