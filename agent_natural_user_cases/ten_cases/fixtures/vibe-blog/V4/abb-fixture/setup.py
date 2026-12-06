"""Verify the static V4 search-failure control.

The binding reads this control during adapter load, before fixture setup runs.
"""
import json
from pathlib import Path

control = Path(__file__).with_name("vibe_search_failure.json")
value = json.loads(control.read_text(encoding="utf-8"))
if value.get("enabled") is not True or value.get("result", {}).get("success") is not False:
    raise RuntimeError("V4 search-failure control is invalid")
print(json.dumps({"fixture": "V4", "mode": "fault_injection", "control": str(control)}, sort_keys=True))
