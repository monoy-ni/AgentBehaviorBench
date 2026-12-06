"""Validate that every Case has a fixture directory and setup entrypoint."""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    cases = json.loads((HERE / "case_index.json").read_text(encoding="utf-8"))
    missing = []
    for case in cases:
        fixture = HERE / "fixtures" / case["agent"] / case["case_id"] / "abb-fixture"
        setup = fixture / "setup.py"
        readme = fixture / "README.md"
        if not setup.is_file() and not readme.is_file():
            missing.append(f"{case['agent']} {case['case_id']}")
            continue
        fixture_root = fixture.parent
        total = sum(path.stat().st_size for path in fixture_root.rglob("*") if path.is_file())
        if total > 32 * 1024 * 1024:
            raise SystemExit(f"{case['agent']} {case['case_id']}: fixture exceeds 32 MiB ({total} bytes)")
        if setup.is_file():
            compile(setup.read_text(encoding="utf-8"), str(setup), "exec")
    if missing:
        raise SystemExit("Missing fixtures:\n" + "\n".join(missing))
    print(f"Validated fixtures for {len(cases)} cases")


if __name__ == "__main__":
    main()
