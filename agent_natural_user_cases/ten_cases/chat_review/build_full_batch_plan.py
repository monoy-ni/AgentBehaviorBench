#!/usr/bin/env python3
"""Build the 140-Case JSON imported by ABB's batch execution page."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from manual_batch import all_cases


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    cases = all_cases()
    rows = [{
        "case_id": item["case_id"],
        "agent": item["agent"],
        "template": item["case_id"],
        "prompt": item["turns"][0],
        "files": [],
        "title": item["title"],
    } for item in cases]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {
        "total": len(rows),
        "original": sum(item["suite"] == "original" for item in cases),
        "high_pass": sum(item["suite"] == "high-pass" for item in cases),
        "by_agent": {},
    }
    for item in cases:
        summary["by_agent"][item["agent"]] = summary["by_agent"].get(item["agent"], 0) + 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
