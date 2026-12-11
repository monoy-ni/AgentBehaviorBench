#!/usr/bin/env python3
"""Merge original and repair reproduction artifacts by Case ID."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def ignore(directory: str, names: list[str]) -> set[str]:
    blocked = {"sdk-repo", "sdk-source", "__pycache__"}
    if Path(directory).name == "otel":
        blocked.add("raw")
    return blocked.intersection(names)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source_root", type=Path)
    parser.add_argument("repair_root", type=Path)
    parser.add_argument("output_root", type=Path)
    args = parser.parse_args()
    case_dirs = {}
    for summary_path in args.source_root.rglob("reproduction_summary.json"):
        summary = load(summary_path)
        case_dirs[summary["case_id"]] = summary_path.parent
    for summary_path in args.repair_root.rglob("reproduction_summary.json"):
        summary = load(summary_path)
        case_dirs[summary["case_id"]] = summary_path.parent
    for case_id, case_dir in case_dirs.items():
        target = args.output_root / case_id
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(case_dir, target, ignore=ignore)
    print(f"Merged {len(case_dirs)} Cases into {args.output_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
