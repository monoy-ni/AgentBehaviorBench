"""Preflight for the SAGA-H08 native cross-field validation case."""
import json

print(json.dumps({
    "fixture": "SAGA-H08",
    "mode": "noop",
    "fault_injection": False,
    "capture": "final wrapper validation error and null candidate",
}, sort_keys=True))
