#!/usr/bin/env python3
"""Merge reproduction artifacts while preserving valid attempts from earlier sources."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ignore(directory: str, names: list[str]) -> set[str]:
    blocked = {"sdk-repo", "sdk-source", "__pycache__"}
    if Path(directory).name == "otel":
        blocked.add("raw")
    return blocked.intersection(names)


def case_map(root: Path) -> dict[str, Path]:
    result = {}
    for summary_path in root.rglob("reproduction_summary.json"):
        summary = load(summary_path)
        if summary.get("case_id"):
            result[summary["case_id"]] = summary_path.parent
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source_root", type=Path)
    parser.add_argument("overlay_root", type=Path)
    parser.add_argument("output_root", type=Path)
    args = parser.parse_args()
    sources = case_map(args.source_root)
    overlays = case_map(args.overlay_root)
    if args.output_root.exists():
        shutil.rmtree(args.output_root)
    args.output_root.mkdir(parents=True)
    for case_id in sorted(set(sources) | set(overlays)):
        source = sources.get(case_id)
        overlay = overlays.get(case_id)
        target = args.output_root / case_id
        if source:
            shutil.copytree(source, target, ignore=ignore)
        elif overlay:
            shutil.copytree(overlay, target, ignore=ignore)
        if source and overlay:
            for attempt in (1, 2):
                overlay_attempt = overlay / f"attempt-{attempt}"
                if not overlay_attempt.is_dir() or not list(overlay_attempt.rglob("trajectory.atif.json")):
                    continue
                target_attempt = target / f"attempt-{attempt}"
                if target_attempt.exists():
                    shutil.rmtree(target_attempt)
                shutil.copytree(overlay_attempt, target_attempt, ignore=ignore)
            source_summary = load(source / "reproduction_summary.json")
            overlay_summary = load(overlay / "reproduction_summary.json")
            attempts = {int(item.get("attempt", 0)): item for item in source_summary.get("attempts", [])}
            for item in overlay_summary.get("attempts", []):
                if int(item.get("trajectories", 0)) > 0 or int(item.get("attempt", 0)) not in attempts:
                    attempts[int(item.get("attempt", 0))] = item
            source_summary["attempts"] = [attempts[key] for key in sorted(attempts)]
            source_summary["overlay_source"] = str(args.overlay_root)
            save(target / "reproduction_summary.json", source_summary)
    print(f"Smart-merged {len(set(sources) | set(overlays))} Cases into {args.output_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
