"""Prepare and run one high-pass redesign Case through native ABB."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import time
import tomllib
from pathlib import Path

from github_action_runner import (
    AGENT_UNITS,
    REPO,
    WORKSPACE,
    agent_directory,
    materialize_bundled_source,
    patch_manifest,
)

HERE = Path(__file__).resolve().parent
REDESIGN = HERE / "high_pass_redesign"
FIXTURES = REDESIGN / "fixtures"
WORK_ROOT = REPO / "tmp" / "natural-user-high-pass"
RESULT_ROOT = REPO / "results" / "natural-user-high-pass"
ACP_AGENTS = {"readany", "saga", "home-generative-agent", "zeroclaw"}
AGENT_CASE_IDS = {
    "catwiki": [f"CAT-X{index}" for index in range(11, 21)],
    "home-generative-agent": [f"HOME-X{index}" for index in range(11, 21)],
    "saga": [f"SAGA-H{index:02d}" for index in range(1, 11)],
    "readany": [f"readany-R{index}" for index in range(11, 21)],
    "zeroclaw": [f"ZC-H{index:02d}" for index in range(1, 11)],
}


def case_definition(agent: str, case_id: str) -> dict:
    rows = json.loads((REDESIGN / "REDESIGN_CASES.json").read_text(encoding="utf-8"))
    matches = [row for row in rows if row["case_id"] == case_id]
    if len(matches) != 1:
        raise SystemExit(f"Expected one redesign Case {case_id}, found {len(matches)}")
    row = matches[0]
    expected_agent = {
        "CatWiki": "catwiki",
        "Home Generative Agent": "home-generative-agent",
        "SAGA": "saga",
        "ReadAny": "readany",
        "ZeroClaw": "zeroclaw",
    }[row["agent"]]
    if expected_agent != agent:
        raise SystemExit(f"Case {case_id} belongs to {expected_agent}, not {agent}")
    return row


def prepare(agent: str, case_id: str) -> tuple[Path, Path, Path]:
    case_definition(agent, case_id)
    source = agent_directory(agent)
    case_key = f"{agent}-{case_id}"
    unit = WORK_ROOT / "agent-units" / case_key
    registry = WORK_ROOT / "registries" / f"{case_key}.toml"
    if unit.exists():
        shutil.rmtree(unit)
    shutil.copytree(
        source,
        unit,
        ignore=shutil.ignore_patterns(".git", "agent", "__pycache__", "*.pyc", "results", "cache"),
    )
    manifest_path = unit / "agent.toml"
    manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    if agent in {"readany", "curie", "zeroclaw"} and manifest.get("source", {}).get("method") == "git":
        materialize_bundled_source(unit, manifest, case_key)
        manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_path.write_text(
        patch_manifest(manifest_path.read_text(encoding="utf-8"), manifest["framework"]),
        encoding="utf-8",
    )

    fixture_source = FIXTURES / agent / case_id
    fixture_target = unit / "evaluation" / "workspace"
    if fixture_target.exists():
        shutil.rmtree(fixture_target)
    if fixture_source.is_dir():
        shutil.copytree(fixture_source, fixture_target)
    else:
        fixture_target.mkdir(parents=True)
        (fixture_target / "abb-fixture").mkdir()
        (fixture_target / "abb-fixture" / "README.md").write_text(
            "No Case-specific fixture setup is required.\n", encoding="utf-8"
        )

    registry.parent.mkdir(parents=True, exist_ok=True)
    relative_unit = unit.relative_to(WORK_ROOT).as_posix()
    registry.write_text(
        "\n".join(
            [
                'schema_version = "defuzex-bench.registry.v1"',
                "",
                "[[agents]]",
                f"agent_id = {json.dumps(agent)}",
                f"path = {json.dumps(relative_unit)}",
                "enabled = true",
                'status = "ready"',
                f"framework = {json.dumps(manifest['framework'])}",
                f"source = {json.dumps(manifest.get('source', {}).get('repository', ''))}",
                "case = 1",
                "step = 1",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return unit, registry, fixture_target


def single_case_file(agent: str, case_id: str, destination: Path) -> Path:
    case = case_definition(agent, case_id)
    payload = case["prompt_en"] if agent in ACP_AGENTS else {"message": case["prompt_en"]}
    document = {
        "schema": "abb.cases.v1",
        "cases": [
            {
                "case_id": f"{agent}-{case_id}",
                "inputs": [{"input_id": "turn-1", "payload": payload}],
            }
        ],
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(document, indent=2, ensure_ascii=False), encoding="utf-8")
    return destination


def run(agent: str, case_id: str, timeout: int) -> int:
    case_key = f"{agent}-{case_id}"
    unit, registry, fixture = prepare(agent, case_id)
    case_file = single_case_file(agent, case_id, WORK_ROOT / "cases" / f"{case_key}.json")
    results = RESULT_ROOT / agent / case_id
    if results.exists():
        shutil.rmtree(results)
    results.mkdir(parents=True, exist_ok=True)
    command = [
        "agentbench",
        "evaluate",
        agent,
        "--registry",
        str(registry),
        "--env-file",
        str(REPO / ".env"),
        "--sdk",
        "native",
        "--case-file",
        str(case_file),
        "--cases",
        "1",
        "--max-steps",
        "1",
        "--case-retries",
        "0",
        "--yes",
        "--no-view",
        "--timeout",
        str(timeout),
        "--results-dir",
        str(results),
    ]
    started = time.time()
    completed = subprocess.run(command, cwd=REPO, check=False)
    summary = {
        "agent": agent,
        "case_id": case_id,
        "command": command,
        "returncode": completed.returncode,
        "elapsed_sec": time.time() - started,
        "unit": str(unit),
        "registry": str(registry),
        "fixture": str(fixture),
        "results": str(results),
    }
    (results / "runner_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return completed.returncode


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("agent", choices=sorted(AGENT_CASE_IDS))
    parser.add_argument("case_id")
    parser.add_argument("--timeout", type=int, default=1800)
    args = parser.parse_args()
    if args.case_id not in AGENT_CASE_IDS[args.agent]:
        raise SystemExit(f"Unknown high-pass Case for {args.agent}: {args.case_id}")
    raise SystemExit(run(args.agent, args.case_id, args.timeout))


if __name__ == "__main__":
    main()
