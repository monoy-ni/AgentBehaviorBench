#!/usr/bin/env python3
"""Rerun one missing reproduction attempt with retries and update its summary."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[3]


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def remove_tree(path: Path) -> None:
    if not path.exists():
        return
    if os.name != "nt":
        subprocess.run(["sudo", "chmod", "-R", "u+w", str(path)], check=False)
    shutil.rmtree(path, ignore_errors=True)
    if path.exists() and os.name != "nt":
        subprocess.run(["sudo", "rm", "-rf", str(path)], check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True, choices=["original", "high-pass"])
    parser.add_argument("--agent", required=True)
    parser.add_argument("--case-short", required=True)
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--attempt", required=True, type=int, choices=[1, 2])
    parser.add_argument("--case-dir", required=True, type=Path)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--retries", type=int, default=3)
    args = parser.parse_args()
    environ = dict(os.environ)
    if args.agent == "zeroclaw":
        environ["ZEROCLAW_runtime_profiles__abb__max_tool_iterations"] = "100"
    if args.suite == "high-pass":
        command = ["python", "agent_natural_user_cases/ten_cases/high_pass_runner.py", args.agent, args.case_short, "--timeout", str(args.timeout)]
        source = ROOT / "results" / "natural-user-high-pass" / args.agent / args.case_short
    else:
        command = ["python", "agent_natural_user_cases/ten_cases/github_action_runner.py", args.agent, args.case_short, "--timeout", str(args.timeout)]
        source = ROOT / "results" / "natural-user-actions" / args.agent / args.case_short
    target = args.case_dir / f"attempt-{args.attempt}"
    history = []
    entry = None
    for retry in range(1, args.retries + 1):
        remove_tree(source)
        remove_tree(target)
        started = time.time()
        log_path = args.case_dir / f"attempt-{args.attempt}-runner-{retry}.log"
        with log_path.open("w", encoding="utf-8") as log:
            completed = subprocess.run(command, cwd=ROOT, env=environ, stdout=log, stderr=subprocess.STDOUT, check=False)
        elapsed = time.time() - started
        if source.is_dir():
            if os.name != "nt":
                subprocess.run(["sudo", "chmod", "-R", "a+rX", str(source)], check=False)
            shutil.copytree(source, target)
        else:
            target.mkdir(parents=True, exist_ok=True)
        run_files = sorted(target.rglob("attempts/*/run.json"))
        submission_files = sorted(target.rglob("steps/0001/submission.json"))
        entry = {
            "attempt": args.attempt,
            "retry": retry,
            "returncode": completed.returncode,
            "elapsed_sec": elapsed,
            "run_status": load(run_files[0]).get("status") if run_files else None,
            "submission_status": load(submission_files[0]).get("result", load(submission_files[0])).get("status") if submission_files else None,
            "trajectories": len(list(target.rglob("trajectory.atif.json"))),
        }
        history.append(entry)
        print(json.dumps(entry, ensure_ascii=False), flush=True)
        if entry["trajectories"] > 0:
            break
    summary_path = args.case_dir / "reproduction_summary.json"
    summary = load(summary_path) if summary_path.is_file() else {"case_id": args.case_id, "agent": args.agent, "suite": args.suite}
    summary["max_tool_iterations"] = 100 if args.agent == "zeroclaw" else None
    attempts = summary.setdefault("attempts", [])
    attempts[:] = [item for item in attempts if int(item.get("attempt", 0)) != args.attempt]
    if entry is not None:
        entry["retry_history"] = history
        attempts.append(entry)
    attempts.sort(key=lambda item: item["attempt"])
    save(summary_path, summary)
    return 0 if entry and entry["trajectories"] > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
