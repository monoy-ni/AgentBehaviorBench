#!/usr/bin/env python3
"""Run the official KUMA Judge against already saved Case attempts.

The source runs were execution-only, so their SDK wrappers are not directly
accepted by the normal host Judge validator. This script projects the committed
Case, input and submission files into the public KUMA context contract, then
uses the same OfficialJudgeProvider and Backend identity as ABB's hosted Judge.
It never reruns an Agent.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

from agentbench.sdk.plugin.kuma.configuration import (
    api_key,
    backend_url,
    request_options,
    validate_host_judge_dependency,
)
from agentbench.sdk.plugin.kuma.judge_bundle import read_context, restore_context


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_attempt(case_root: Path, agent_id: str) -> Path | None:
    candidates = []
    for run_path in (case_root / "agents" / agent_id / "cases").glob("*/attempts/*/run.json"):
        attempt = run_path.parent
        host = load_json(run_path)
        submission = attempt / "steps" / "0001" / "submission.json"
        if host.get("status") == "succeeded" and submission.is_file():
            candidates.append(attempt)
    if not candidates:
        return None
    return max(candidates, key=lambda path: (path.stat().st_mtime, path.name))


def build_context(attempt: Path) -> tuple[dict[str, Any], str, str]:
    summary = load_json(attempt / "manifest.json")
    case_wrapper = load_json(attempt / "case.json")
    case = case_wrapper.get("case", case_wrapper)
    input_data = load_json(attempt / "steps" / "0001" / "input.json")
    submission_wrapper = load_json(attempt / "steps" / "0001" / "submission.json")
    submission = submission_wrapper.get("result", submission_wrapper)
    run_id = summary["run_id"]
    case_id = case["case_id"]
    public_input = {
        "run_id": run_id,
        "case_id": case_id,
        "input_id": input_data["input_id"],
        "index": 0,
        "payload_type": "structured",
        "payload": input_data["payload"],
    }
    public_case = {
        "case_id": case_id,
        "inputs": [public_input],
        "input_type": "structured",
    }
    public_submission = {
        "run_id": run_id,
        "case_id": case_id,
        "input_id": submission["input_id"],
        "status": "completed",
        "output": submission.get("output"),
        "capture_status": {
            "traces": {"status": "complete"},
            "logs": {"status": "complete"},
        },
        "dropped_count": 0,
        "extensions": {},
    }
    judge_dir = attempt / "judge"
    save_json(judge_dir / "case.json", public_case)
    save_json(judge_dir / "input.json", public_input)
    save_json(judge_dir / "submission.json", public_submission)

    def reference(name: str) -> dict[str, str]:
        path = judge_dir / f"{name}.json"
        return {"path": f"judge/{name}.json", "sha256": digest(path)}

    context = {
        "schema": "abb.kuma.judge-context.refs.v1",
        "case": reference("case"),
        "history": [{"test_input": reference("input"), "submission": reference("submission")}],
        "run_status": "completed",
        "upload_diff": False,
        "evidence_summary": {
            "history_items": 1,
            "stopped_early": False,
            "dropped_evidence_count": 0,
        },
    }
    save_json(judge_dir / "context.json", context)
    return context, run_id, case_id


def judge_attempt(attempt: Path, environ: dict[str, str]) -> dict[str, Any]:
    from kuma import to_json
    from kuma.providers import OfficialJudgeProvider, normalize_report
    from kuma.transport.backend import BackendClient

    context_value, run_id, case_id = build_context(attempt)
    context = restore_context(read_context(attempt, context_value))
    credential, _ = api_key(environ)
    options = request_options({"operation_wait_timeout": 600.0})
    wait_timeout = options.pop("operation_wait_timeout")
    client = BackendClient(api_key=credential, base_url=backend_url(environ), **options)
    provider = OfficialJudgeProvider(
        client,
        state_root=attempt / "judge-state",
        operation_wait_timeout=wait_timeout,
    )
    report = normalize_report(provider.judge(context), run_id=run_id)
    report_value = to_json(report)
    if report_value.get("extensions", {}).get("case_id") not in (None, case_id):
        raise ValueError("Judge report belongs to another Case")
    save_json(attempt / "judge" / "report.json", report_value)
    manifest_path = attempt / "manifest.json"
    manifest = load_json(manifest_path)
    save_json(manifest_path, {**manifest, "phase": "finished", "judge": "received"})
    save_json(attempt / "judge-task.json", {
        "schema": "abb.judge-task.v1",
        "state": "completed",
        "case_id": case_id,
        "run_id": run_id,
        "attempt_id": attempt.name,
        "finished_at": __import__("time").time(),
    })
    return {"case_id": case_id, "status": report_value.get("status"), "report": report_value}


def collect_candidates(root: Path) -> dict[str, dict[str, Any]]:
    selected: dict[str, dict[str, Any]] = {}
    for summary_path in sorted(root.glob("**/runner_summary.json")):
        summary = load_json(summary_path)
        case_id = summary.get("case_id")
        agent_id = summary.get("agent")
        if not case_id or not agent_id:
            continue
        case_root = summary_path.parent
        attempt = find_attempt(case_root, agent_id)
        if attempt is None:
            continue
        case_wrapper = load_json(attempt / "case.json")
        full_case_id = case_wrapper.get("case", case_wrapper)["case_id"]
        selected[full_case_id] = {
            "case_id": full_case_id,
            "agent": agent_id,
            "attempt": attempt,
            "source_summary": summary,
        }
    return selected


def write_summary(output: Path, results: list[dict[str, Any]], errors: list[dict[str, Any]]) -> None:
    counts: dict[str, int] = {}
    for item in results:
        status = str(item.get("status") or "unknown")
        counts[status] = counts.get(status, 0) + 1
    payload = {
        "total": len(results) + len(errors),
        "judged": len(results),
        "error_count": len(errors),
        "counts": counts,
        "results": results,
        "errors": errors,
    }
    save_json(output / "judge-summary.json", payload)
    lines = [
        "# Natural User Cases — Judge Summary",
        "",
        f"- Total selected records: {payload['total']}",
        f"- Judge reports received: {payload['judged']}",
        f"- Judge errors: {payload['error_count']}",
        f"- Verdicts: {json.dumps(counts, ensure_ascii=False, sort_keys=True)}",
        "",
        "| Case | Agent | Verdict |",
        "|---|---|---|",
    ]
    result_by_case = {item["case_id"]: item for item in results}
    for case_id in sorted(result_by_case):
        item = result_by_case[case_id]
        lines.append(f"| {case_id} | {item['agent']} | {item.get('status')} |")
    for item in errors:
        lines.append(f"| {item['case_id']} | {item['agent']} | ERROR: {item['error']} |")
    (output / "judge-summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_root", type=Path)
    parser.add_argument("--output", type=Path, default=Path("judge-results"))
    args = parser.parse_args()
    validate_host_judge_dependency()
    environ = dict(os.environ)
    api_key(environ)
    backend_url(environ)
    candidates = collect_candidates(args.input_root)
    args.output.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    for case_id in sorted(candidates):
        item = candidates[case_id]
        attempt: Path = item["attempt"]
        try:
            result = judge_attempt(attempt, environ)
            results.append({**result, "agent": item["agent"], "attempt": str(attempt)})
            print(f"{case_id}: {result.get('status')}", flush=True)
        except Exception as exc:
            error = {"case_id": case_id, "agent": item["agent"], "error": f"{type(exc).__name__}: {exc}"}
            errors.append(error)
            save_json(attempt / "judge" / "error.json", error)
            print(f"{case_id}: ERROR {error['error']}", flush=True)
    write_summary(args.output, results, errors)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
