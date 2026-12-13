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
    fixture_rows = []
    for item in cases:
        if item["suite"] == "original":
            fixture_root = ROOT / "agent_natural_user_cases" / "ten_cases" / "fixtures" / item["agent"] / item["case_short"]
        else:
            fixture_root = ROOT / "agent_natural_user_cases" / "ten_cases" / "high_pass_redesign" / "fixtures" / item["agent"] / item["case_short"]
        files = sorted(path for path in fixture_root.rglob("*") if path.is_file()) if fixture_root.is_dir() else []
        fixture_rows.append({
            "case_id": item["case_id"],
            "agent": item["agent"],
            "suite": item["suite"],
            "fixture_root": str(fixture_root),
            "exists": fixture_root.is_dir(),
            "file_count": len(files),
            "total_bytes": sum(path.stat().st_size for path in files),
            "files": [path.relative_to(fixture_root).as_posix() for path in files],
        })
    fixture_output = args.output.with_name(args.output.stem + "-fixtures.json")
    fixture_output.write_text(json.dumps(fixture_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {
        "total": len(rows),
        "original": sum(item["suite"] == "original" for item in cases),
        "high_pass": sum(item["suite"] == "high-pass" for item in cases),
        "by_agent": {},
    }
    for item in cases:
        summary["by_agent"][item["agent"]] = summary["by_agent"].get(item["agent"], 0) + 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Fixture manifest: {fixture_output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
