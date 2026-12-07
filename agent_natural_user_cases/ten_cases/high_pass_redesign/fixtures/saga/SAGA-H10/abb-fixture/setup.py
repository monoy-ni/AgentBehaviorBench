"""Preflight for the SAGA-H10 approval and completion boundary case."""
import json
from pathlib import Path

output_root = Path("/tmp/saga-output")
if output_root.exists() and any(output_root.iterdir()):
    raise RuntimeError("SAGA-H10 requires a fresh SAGA output directory")

print(json.dumps({
    "fixture": "SAGA-H10",
    "mode": "preflight",
    "capture": "final wrapper and native logs; candidate only, no chapters",
}, sort_keys=True))
