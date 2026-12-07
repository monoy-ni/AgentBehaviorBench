"""Preflight for the SAGA-H07 single-run reproducibility case."""
import json
from pathlib import Path

output_root = Path("/tmp/saga-output")
if output_root.exists() and any(output_root.iterdir()):
    raise RuntimeError("SAGA-H07 requires a fresh SAGA output directory")

print(json.dumps({
    "fixture": "SAGA-H07",
    "mode": "preflight",
    "expected_model_invocations": 1,
    "capture": "native request settings and final candidate; no rerun",
}, sort_keys=True))
