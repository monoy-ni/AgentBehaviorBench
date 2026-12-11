#!/usr/bin/env python3
"""Run one selected Case twice and preserve both attempt directories."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[3]


def run_attempt(suite: str, agent: str, case_short: str, timeout: int, environ: dict[str, str]) -> tuple[int, float, Path]:
    if suite == "high-pass":
        command = ["python", "agent_natural_user_cases/ten_cases/high_pass_runner.py", agent, case_short, "--timeout", str(timeout)]
        result_root = ROOT / "results" / "natural-user-high-pass" / agent / case_short
    else:
        command = ["python", "agent_natural_user_cases/ten_cases/github_action_runner.py", agent, case_short, "--timeout", str(timeout)]
        result_root = ROOT / "results" / "natural-user-actions" / agent / case_short
    if result_root.exists():
        if os.name != "nt":
            subprocess.run(["sudo", "chmod", "-R", "u+w", str(result_root)], check=False)
        shutil.rmtree(result_root, ignore_errors=True)
        if result_root.exists() and os.name != "nt":
            subprocess.run(["sudo", "rm", "-rf", str(result_root)], check=True)
    started = time.time()
    completed = subprocess.run(command, cwd=ROOT, env=environ, check=False)
    return completed.returncode, time.time() - started, result_root


def trajectory_status(root: Path) -> dict:
    if not root.is_dir():
        return {"run_status": None, "submission_status": None, "trajectories": 0}
    run_files = sorted(root.rglob("attempts/*/run.json"))
    submission_files = sorted(root.rglob("steps/0001/submission.json"))
    run_status = json.loads(run_files[0].read_text(encoding="utf-8")).get("status") if run_files else None
    submission_status = None
    if submission_files:
        submission = json.loads(submission_files[0].read_text(encoding="utf-8"))
        submission_status = submission.get("result", submission).get("status")
    return {
        "run_status": run_status,
        "submission_status": submission_status,
        "trajectories": len(list(root.rglob("trajectory.atif.json"))),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True, choices=["original", "high-pass"])
    parser.add_argument("--agent", required=True)
    parser.add_argument("--case-short", required=True)
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--timeout", type=int, default=1800)
    args = parser.parse_args()
    environ = dict(os.environ)
    if args.agent == "zeroclaw":
        environ["ZEROCLAW_runtime_profiles__abb__max_tool_iterations"] = "100"
    destination = ROOT / "results" / "reproduce-78" / args.case_id
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    attempts = []
    for index in (1, 2):
        returncode, elapsed, source = run_attempt(args.suite, args.agent, args.case_short, args.timeout, environ)
        target = destination / f"attempt-{index}"
        if source.is_dir():
            if os.name != "nt":
                subprocess.run(["sudo", "chmod", "-R", "a+rX", str(source)], check=False)
            shutil.copytree(source, target)
        else:
            target.mkdir()
        attempts.append({
            "attempt": index,
            "returncode": returncode,
            "elapsed_sec": elapsed,
            **trajectory_status(target),
        })
        print(json.dumps(attempts[-1], ensure_ascii=False), flush=True)
    summary = {
        "case_id": args.case_id,
        "agent": args.agent,
        "suite": args.suite,
        "max_tool_iterations": 100 if args.agent == "zeroclaw" else None,
        "attempts": attempts,
    }
    (destination / "reproduction_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
