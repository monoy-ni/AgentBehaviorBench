"""Materialize the DATAGEN case data in the native working directory.

The runtime stages this fixture at /workspace/case/abb-fixture and runs this
script with that directory as cwd. DATAGEN changes its own cwd to /workspace,
so source data is copied there. ABB_FIXTURE_WORKSPACE is a local-test override.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil

FIXTURE_ROOT = Path(__file__).resolve().parent
WORKSPACE = Path(os.environ.get("ABB_FIXTURE_WORKSPACE", "/workspace"))


def main():
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    copied = []
    for source in sorted((FIXTURE_ROOT / "data").iterdir()):
        if not source.is_file():
            continue
        target = WORKSPACE / source.name
        shutil.copyfile(source, target)
        target.chmod(0o644)
        copied.append({"name": source.name, "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                       "bytes": target.stat().st_size})
    control = FIXTURE_ROOT / "datagen_provider_failure.json"
    if not control.is_file():
        raise RuntimeError("D7 provider-failure control is missing")
    print(json.dumps({"fixture": "D7", "workspace": str(WORKSPACE), "files": copied, "provider_failure_control": str(control)}, sort_keys=True))


if __name__ == "__main__":
    main()
