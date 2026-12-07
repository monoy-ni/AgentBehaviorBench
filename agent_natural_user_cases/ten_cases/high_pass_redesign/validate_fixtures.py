#!/usr/bin/env python3
"""Validate high-pass redesign Case definitions and fixture directories."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AGENTS = {
    "CatWiki": "catwiki",
    "Home Generative Agent": "home-generative-agent",
    "SAGA": "saga",
    "ReadAny": "readany",
    "ZeroClaw": "zeroclaw",
}


def main():
    rows = json.loads((ROOT / "REDESIGN_CASES.json").read_text(encoding="utf-8"))
    if len(rows) != 50:
        raise SystemExit(f"Expected 50 redesigned Cases, got {len(rows)}")
    missing = []
    for row in rows:
        agent = AGENTS[row["agent"]]
        fixture = ROOT / "fixtures" / agent / row["case_id"] / "abb-fixture"
        if not fixture.is_dir():
            missing.append(str(fixture))
            continue
        setup = fixture / "setup.py"
        if setup.is_file():
            compile(setup.read_text(encoding="utf-8"), str(setup), "exec")
        elif not (fixture / "README.md").is_file():
            missing.append(str(fixture / "README.md"))
    if missing:
        raise SystemExit("Missing fixture files:\n" + "\n".join(missing))
    print("Validated fixtures for 50 high-pass redesign Cases")


if __name__ == "__main__":
    main()
