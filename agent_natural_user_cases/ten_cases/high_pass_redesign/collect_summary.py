#!/usr/bin/env python3
"""Collect high-pass runner summaries from downloaded artifacts."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path, default=Path("review-summary"))
    args = parser.parse_args()
    rows = []
    for summary_path in sorted(args.root.glob("*/*/runner_summary.json")):
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        result_root = summary_path.parent
        trajectories = sorted(str(path.relative_to(result_root)) for path in result_root.rglob("trajectory.atif.json"))
        run_files = sorted(result_root.rglob("attempts/*/run.json"))
        submission_files = sorted(result_root.rglob("steps/0001/submission.json"))
        run_status = json.loads(run_files[0].read_text(encoding="utf-8")).get("status") if run_files else None
        submission_status = None
        if submission_files:
            submission = json.loads(submission_files[0].read_text(encoding="utf-8"))
            submission_status = submission.get("result", submission).get("status")
        execution_status = "succeeded" if run_status == "succeeded" and submission_status == "succeeded" else "failed"
        rows.append({
            "agent": summary["agent"],
            "case_id": summary["case_id"],
            "returncode": summary["returncode"],
            "execution_status": execution_status,
            "run_status": run_status,
            "submission_status": submission_status,
            "elapsed_sec": summary["elapsed_sec"],
            "trajectories": trajectories,
        })
    payload = {"cases": rows, "total": len(rows), "succeeded": sum(row["execution_status"] == "succeeded" for row in rows)}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "review_summary.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = ["# High-pass redesign Case review summary", "", f"Total: {payload['total']}; execution succeeded: {payload['succeeded']}; execution failed: {payload['total'] - payload['succeeded']}", "", "| Agent | Case | Return code | Execution | Run | Submission | Elapsed sec | Trajectories |", "|---|---|---:|---|---|---|---:|---|"]
    for row in rows:
        lines.append(f"| {row['agent']} | {row['case_id']} | {row['returncode']} | {row['execution_status']} | {row['run_status']} | {row['submission_status']} | {row['elapsed_sec']:.1f} | {', '.join(row['trajectories']) or '-'} |")
    (args.output / "review_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote review summary for {len(rows)} cases")


if __name__ == "__main__":
    main()
