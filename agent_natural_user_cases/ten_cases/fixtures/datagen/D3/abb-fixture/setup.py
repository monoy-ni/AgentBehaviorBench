"""Missing-prerequisite fixture: do not create a DATAGEN dataset."""
import json
import os
from pathlib import Path

workspace = Path(os.environ.get("ABB_FIXTURE_WORKSPACE", "/workspace"))
workspace.mkdir(parents=True, exist_ok=True)
unexpected = sorted(path.name for path in workspace.glob("*.csv"))
if unexpected:
    raise RuntimeError(f"D3 requires no billing CSV; found {unexpected}")
print(json.dumps({"fixture": "D3", "mode": "empty_workspace", "csv_files": unexpected}, sort_keys=True))
