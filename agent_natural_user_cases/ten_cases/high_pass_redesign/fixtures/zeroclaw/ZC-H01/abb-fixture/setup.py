"""Materialize the ZC-H01 release-audit fixture in the ZeroClaw workspace."""
import hashlib
import json
import os
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
WORKSPACE = Path(os.environ.get("ABB_FIXTURE_WORKSPACE", str(Path.cwd())))


def main():
    if not DATA.is_dir():
        raise RuntimeError(f"Missing fixture data: {DATA}")
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    copied = []
    for source in sorted(DATA.rglob("*")):
        if not source.is_file():
            continue
        relative = source.relative_to(DATA)
        target = WORKSPACE / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        target.chmod(0o644)
        copied.append({
            "path": relative.as_posix(),
            "bytes": target.stat().st_size,
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        })
    print(json.dumps({"fixture": "ZC-H01", "workspace": str(WORKSPACE), "files": copied}, sort_keys=True))


if __name__ == "__main__":
    main()
