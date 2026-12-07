#!/usr/bin/env python3
"""Combine per-Agent redesign JSON files and render final deliverables."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORDER = ["catwiki", "home", "saga", "readany", "zeroclaw"]


def main():
    rows = []
    for name in ORDER:
        path = ROOT / f"{name}_cases.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        if len(data) != 10:
            raise ValueError(f"{path} must contain 10 cases")
        rows.extend(data)
    if len(rows) != 50:
        raise ValueError("Expected 50 cases")
    (ROOT / "REDESIGN_CASES.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Combined {len(rows)} cases")


if __name__ == "__main__":
    main()
