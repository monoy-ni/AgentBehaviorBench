#!/usr/bin/env python3
"""List reproduced Cases that do not yet have two valid trajectory attempts."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("artifact_root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    matrix = {item["case_id"]: item for item in load(ROOT / "results" / "reproduce-78-matrix.json")}
    incomplete = []
    for summary_path in sorted(args.artifact_root.rglob("reproduction_summary.json")):
        summary = load(summary_path)
        case_id = summary.get("case_id")
        if case_id not in matrix:
            continue
        attempts = summary.get("attempts", [])
        valid = {int(item.get("attempt", 0)) for item in attempts if int(item.get("trajectories", 0)) > 0}
        missing = [index for index in (1, 2) if index not in valid]
        if missing:
            incomplete.append({**matrix[case_id], "case_dir": str(summary_path.parent), "missing_attempts": missing})
    payload = {"incomplete": incomplete, "count": len(incomplete)}
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
