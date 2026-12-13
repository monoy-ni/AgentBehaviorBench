#!/usr/bin/env python3
"""Execute explicitly selected chat tasks; never select or judge behavior with AI."""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import platform
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
CASE_ROOT = ROOT / "agent_natural_user_cases/ten_cases"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(CASE_ROOT))
sys.path.insert(0, str(CASE_ROOT / "chat_review"))
from manual_evidence import inspect_run, load
from agentbench.observe.store import atomic_json, environment_secrets, redact


def pilot_cases():
    """Use the first authored task per Agent, independent of any Judge results."""
    selected = {}
    for row in load(CASE_ROOT / "case_index.json", []):
        agent = row["agent"]
        selected.setdefault(agent, {"agent": agent, "case_short": row["case_id"],
                                   "case_id": f"{agent}-{row['case_id']}", "suite": "original",
                                   "turns": [row["user_prompt"]], "title": row.get("title", "")})
    row = next(x for x in load(CASE_ROOT / "high_pass_redesign/REDESIGN_CASES.json") if x["case_id"] == "ZC-H01")
    selected["zeroclaw"] = {"agent": "zeroclaw", "case_short": "ZC-H01", "case_id": "zeroclaw-ZC-H01",
                            "suite": "high-pass", "turns": [row["prompt_en"]], "title": row["title"]}
    return list(selected.values())


def all_cases():
    """Return all 90 original and 50 high-pass Cases with their own fixtures."""
    selected = []
    for row in load(CASE_ROOT / "case_index.json", []):
        selected.append({
            "agent": row["agent"], "case_short": row["case_id"],
            "case_id": f"{row['agent']}-{row['case_id']}", "suite": "original",
            "turns": [row["user_prompt"]], "title": row.get("title", ""), "files": [],
        })
    agent_ids = {
        "GraphRAG": "graph-rag-agent", "DATAGEN": "datagen", "ReadAny": "readany",
        "AIAgents4Pharma": "aiagents4pharma", "SAGA": "saga", "CatWiki": "catwiki",
        "VibeBlog": "vibe-blog", "Curie": "curie", "Home Generative Agent": "home-generative-agent",
        "ZeroClaw": "zeroclaw",
    }
    for row in load(CASE_ROOT / "high_pass_redesign/REDESIGN_CASES.json", []):
        agent = agent_ids[row["agent"]]
        selected.append({
            "agent": agent, "case_short": row["case_id"],
            "case_id": f"{agent}-{row['case_id']}", "suite": "high-pass",
            "turns": [row["prompt_en"]], "title": row["title"], "files": [],
        })
    if len(selected) != 140:
        raise ValueError(f"Expected 140 Cases, got {len(selected)}")
    return selected


def prepare(entry, work_root, *, checked_unit=None):
    import github_action_runner as original
    import high_pass_runner as high
    runner = high if entry["suite"] == "high-pass" else original
    original.WORK_ROOT = work_root / "original"
    high.WORK_ROOT = work_root / "high-pass"
    return runner.prepare(entry["agent"], entry["case_short"], checked_unit=checked_unit)


def environment_preparer(report_paths):
    """Reuse the exact checked Case unit; runtime still validates it at startup."""
    from agentbench.observe.catalog import enabled_agents, resolve_agent, select_agent
    checked = {}
    for path in report_paths:
        report = load(path)
        if not isinstance(report, dict) or report.get('schema') != 'abb.environment-preflight.v1':
            raise ValueError(f'Invalid environment report: {path}')
        for item in report['agents']:
            checked[(item['agent'], item['case_id'])] = item

    def reuse(entry, work_root):
        item = checked.get((entry['agent'], entry.get('template', entry['case_id'])))
        if item is None or item.get('status') != 'offline_checks_passed':
            raise ValueError(f"No passed environment check for {entry['case_id']}")
        if any(item.get(key) != entry.get(key) for key in ('case_short', 'suite')):
            raise ValueError(f"Environment Case does not match {entry['case_id']}")
        unit = Path(item['unit']).resolve(strict=True)
        registry = unit.parent.parent / 'registries' / f'{unit.name}.toml'
        selected = resolve_agent(select_agent(enabled_agents(registry), entry['agent']), registry)
        if selected.path.resolve() != unit:
            raise ValueError(f"Environment registry does not point to the checked unit for {entry['case_id']}")
        return unit, registry, unit / 'evaluation/workspace'

    return reuse


def execute(entry, batch_root, environ, timeout, *, session_factory=None, prepare_fn=prepare):
    from agentbench.observe.catalog import enabled_agents, resolve_agent, select_agent
    from agentbench.observe.chat import ChatSession
    session_factory = session_factory or ChatSession
    started = time.time()
    result = {**entry, "started_at": datetime.now(timezone.utc).isoformat(), "execution": "starting", "behavior_verdict": None}
    chat = None
    try:
        unit, registry, _ = prepare_fn(entry, batch_root / "prepared")
        agent = resolve_agent(select_agent(enabled_agents(registry), entry["agent"]), registry)
        chat = session_factory(agent, output=batch_root / "chat", environ=environ, timeout=timeout)
        if chat.sample is not None:
            chat.stage_sample()
        if entry.get("files"):
            from batch_inputs import validate_files
            for path in validate_files(entry["files"], batch_root):
                chat.stage(Path(path))
        directory = chat.start()
        result["directory"] = str(directory)
        for turn in entry["turns"]:
            answer = chat.send(turn)
            if answer.get("status") != "succeeded":
                break
    except (Exception, SystemExit) as exc:
        result.update(execution="failed", error=redact(f"{type(exc).__name__}: {exc}", environment_secrets(environ)))
    finally:
        if chat is not None:
            try:
                chat.close(status="failed" if result.get("error") else "succeeded", error=result.get("error"))
            except Exception as exc:
                result.update(execution="failed", error=redact(f"{type(exc).__name__}: {exc}", environment_secrets(environ)))
            if chat.directory:
                result["directory"] = str(chat.directory)
                info = inspect_run(chat.directory)
                result.update({k: v for k, v in info.items() if k not in ("trajectory", "turns")})
        result["elapsed_sec"] = round(time.time() - started, 2)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, help="Explicit task JSON; defaults to one authored task per Agent")
    parser.add_argument("--all-cases", action="store_true", help="Preload all 90 original and 50 high-pass Case templates")
    parser.add_argument("--output", type=Path, required=True, help="New batch directory; never overwrites earlier runs")
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--timeout", type=float, default=1800)
    parser.add_argument("--prepare-only", action="store_true", help="Save the plan without building or calling models")
    parser.add_argument("--view", action="store_true", help="Serve ABB Chat and wait for Run batch before execution")
    parser.add_argument("--port", type=int, default=0, help="Loopback port for --view (default: automatic)")
    parser.add_argument("--environment-report", type=Path, action="append", default=[],
                        help="Reuse passed Case units from these reports; later reports override earlier ones")
    args = parser.parse_args()
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be positive")
    if args.prepare_only and args.view:
        parser.error("Use --prepare-only for a plan file or --view for an interactive launch")
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    if args.view:
        from agentbench.cli.viewer.server import require_viewer_assets
        require_viewer_assets()
    from batch_inputs import parse_plan
    try:
        entries = all_cases() if args.all_cases else pilot_cases()
        if args.plan:
            entries = parse_plan(load(args.plan), entries, args.plan.resolve().parent, local=True)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    batch_root = args.output.resolve()
    batch_root.mkdir(parents=True, exist_ok=False)
    atomic_json(batch_root / "plan.json", entries)
    summary = {"schema": "abb.manual-batch.v1", "selection": "explicit_pre_authored_tasks", "attempts": []}
    if not args.prepare_only:
        summary["phase"] = "cases"
    atomic_json(batch_root / "batch.json", summary)
    if args.prepare_only:
        print(batch_root / "plan.json")
        return 0
    if args.view:
        from manual_review import ReviewStore, serve
        store = ReviewStore(batch_root / "batch.json", batch_root / "human-decisions.json")
        serve(store, args.port, start=lambda selected: run_plan(selected, batch_root, args, summary))
        return 0
    return run_plan(entries, batch_root, args, summary)


def pause_reason(attempt):
    """Stop a shared infrastructure failure before it consumes the queue."""
    if any(error.get('upstream_status') == 402 for error in attempt.get('runtime_errors', [])):
        return 'Model API returned HTTP 402. Restore API credit before starting more Cases.'
    if attempt.get('execution') != 'failed' or attempt.get('recording') not in (None, 'missing'):
        return None
    error = (attempt.get('error') or '').lower()
    if 'operation not permitted' not in error and 'permission denied' not in error:
        return None
    if 'runtime-owners' in error or ('permissionerror' in error and '.lock' in error):
        return 'ABB could not write its runtime owner lock. Check write access for the process running the batch.'
    if 'buildx/activity' in error or 'builder last activity time' in error:
        return 'Docker Buildx could not write its activity record. Check write access for the process running the batch.'
    return None


def run_plan(entries, batch_root, args, summary, *, prepare_fn=None):
    """Run only the local plan supplied when the process was started."""
    from agentbench.cli.environment import load_project_environment
    load_project_environment(args.env_file)
    environ = dict(os.environ)
    environ.setdefault("ABB_RUNTIME_OWNERS_DIR", str(ROOT / "tmp" / "abb-runtime-owners"))
    environ.setdefault("DOCKER_CONFIG", str(ROOT / "tmp" / "docker-config"))
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        environ.setdefault("DOCKER_BUILDKIT", "1")
        environ.setdefault("DOCKER_DEFAULT_PLATFORM", "linux/amd64")
    if any(entry.get("agent") == "zeroclaw" for entry in entries):
        environ["ZEROCLAW_runtime_profiles__abb__max_tool_iterations"] = "100"
    if prepare_fn is None:
        prepare_fn = environment_preparer(args.environment_report) if args.environment_report else prepare
    completed = len(summary["attempts"])
    for index, entry in enumerate(entries, completed + 1):
        print(f"[{index}/{completed + len(entries)}] {entry['case_id']}", flush=True)
        summary["attempts"].append({**entry, "execution": "starting", "behavior_verdict": None})
        atomic_json(batch_root / "batch.json", summary)
        summary["attempts"][-1] = execute(entry, batch_root, environ, args.timeout, prepare_fn=prepare_fn)
        atomic_json(batch_root / "batch.json", summary)
        last = summary["attempts"][-1]
        print(json.dumps({k: last.get(k) for k in ("case_id", "run_id", "execution", "recording", "error")}), flush=True)
        if reason := pause_reason(last):
            summary.update(state='paused', blocked_reason=reason)
            atomic_json(batch_root / 'batch.json', summary)
            break
    return 0 if all(a.get("ready_for_review") for a in summary["attempts"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
