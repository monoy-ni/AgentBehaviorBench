"""Prepare a per-case Agent unit and run one native ABB Case.

This runner is intentionally workflow-specific. It copies an Agent unit into a
temporary registry root, injects a workspace fixture, and invokes ABB without a
Judge so the resulting artifacts can be reviewed manually.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
AGENT_UNITS = REPO / "resources" / "agents"
FIXTURES = HERE / "fixtures"
WORK_ROOT = REPO / "tmp" / "natural-user-actions"
RESULT_ROOT = REPO / "results" / "natural-user-actions"
WORKSPACE = "/workspace/case"


def agent_directory(agent: str) -> Path:
    matches = sorted(AGENT_UNITS.glob(f"*-{agent}"))
    if len(matches) != 1:
        raise SystemExit(f"Expected one Agent unit for {agent}, found {matches}")
    return matches[0]


def patch_manifest(text: str, framework: str) -> str:
    # Stage fixtures in the image's declared workspace. In particular, the
    # ZeroClaw image only supplies /home/agent/workspace as a writable root.
    manifest = tomllib.loads(text)
    workspace = manifest.get("evaluation", {}).get("workspace", {}).get("path", WORKSPACE)
    block = (
        "[evaluation.workspace]\n"
        f'path = {json.dumps(workspace)}\n'
        'initial_state = "fixture"\n'
        'fixture = "evaluation/workspace"\n'
    )
    pattern = re.compile(r"^\[evaluation\.workspace\]\n.*?(?=^\[|\Z)", re.MULTILINE | re.DOTALL)
    if pattern.search(text):
        text = pattern.sub(block, text, count=1)
    else:
        text = text.rstrip() + "\n\n" + block
    if framework == "acp":
        adapter = re.compile(r"^\[adapter\]\n.*?(?=^\[|\Z)", re.MULTILINE | re.DOTALL)
        match = adapter.search(text)
        if not match:
            raise SystemExit("ACP Agent manifest has no [adapter] section")
        section = match.group(0)
        section = re.sub(r'^cwd\s*=\s*".*?"', lambda _: f'cwd = {json.dumps(workspace)}',
                         section, flags=re.MULTILINE)
        text = text[:match.start()] + section + text[match.end():]
    return text


def materialize_bundled_source(unit: Path, manifest: dict, case_key: str, *, checked_unit=None) -> None:
    """Materialize pinned sources that ABB's Git preparer cannot accept."""
    source = manifest.get("source", {})
    if source.get("method") != "git":
        return
    repository = source.get("repository")
    revision = source.get("revision")
    if not repository or not revision:
        return
    if checked_unit is not None:
        # Reuse only the checked upstream source. Each Case still supplies its
        # own bindings, workspace, manifest and registration.
        checked = tomllib.loads((checked_unit / "agent.toml").read_text(encoding="utf-8"))["source"]
        if (checked.get("method"), checked.get("repository"), checked.get("revision")) != (
                "bundled", repository, revision):
            raise ValueError(f"Checked source does not match the pinned revision for {case_key}")
        source_tree = checked_unit / "agent"
        if not source_tree.is_dir() or source_tree.is_symlink() or any(p.is_symlink() for p in source_tree.rglob("*")):
            raise ValueError(f"Missing or linked source for {case_key}")
        install_bundled_source(source_tree, unit)
        return
    checkout = WORK_ROOT / "sources" / case_key
    if checkout.exists():
        shutil.rmtree(checkout)
    checkout.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", str(checkout)], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", str(checkout), "remote", "add", "origin", repository], check=True)
    subprocess.run(
        ["git", "-C", str(checkout), "fetch", "--depth", "1", "origin", revision],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(["git", "-C", str(checkout), "checkout", "FETCH_HEAD"], check=True, capture_output=True, text=True)
    # The Curie Dockerfile consumes only agent/curie, so upstream submodules are
    # not required for these Cases and are intentionally left uninitialized.
    for path in sorted(checkout.rglob("*"), key=lambda item: len(item.parts), reverse=True):
        if path.is_symlink():
            target = path.resolve()
            if not target.is_relative_to(checkout.resolve()):
                raise RuntimeError(f"Source symlink escapes repository: {path}")
            if path.is_dir():
                data = target
            else:
                data = target
            path.unlink()
            if data.is_dir():
                shutil.copytree(data, path, symlinks=False)
            else:
                shutil.copyfile(data, path)
    for path in sorted(checkout.rglob(".git"), key=lambda item: len(item.parts), reverse=True):
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
    install_bundled_source(checkout, unit)


def install_bundled_source(checkout: Path, unit: Path) -> None:
    destination = unit / "agent"
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(checkout, destination, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"))
    manifest_path = unit / "agent.toml"
    text = manifest_path.read_text(encoding="utf-8")
    text = re.sub(r'(?m)^method\s*=\s*"git"', 'method = "bundled"', text, count=1)
    manifest_path.write_text(text, encoding="utf-8")


def prepare(agent: str, case_id: str, *, checked_unit=None) -> tuple[Path, Path, Path]:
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
    if agent == "graph-rag-agent":
        dockerfile = unit / "Dockerfile"
        text = dockerfile.read_text(encoding="utf-8")
        text = re.sub(r"(?m)^FROM\s+(?!--platform)", "FROM --platform=linux/amd64 ", text)
        dockerfile.write_text(text, encoding="utf-8")
    manifest_path = unit / "agent.toml"
    manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    if agent in {"readany", "curie"}:
        materialize_bundled_source(unit, manifest, case_key, checked_unit=checked_unit)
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
    index = json.loads((HERE / "case_index.json").read_text(encoding="utf-8"))
    selected = [case for case in index if case["agent"] == agent and case["case_id"] == case_id]
    if len(selected) != 1:
        raise SystemExit(f"Case not found: {agent} {case_id}")
    case = selected[0]
    acp_agents = {"readany", "saga", "home-generative-agent"}
    payload = case["user_prompt"] if agent in acp_agents else {"message": case["user_prompt"]}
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
    parser.add_argument("agent")
    parser.add_argument("case_id")
    parser.add_argument("--timeout", type=int, default=1800)
    args = parser.parse_args()
    raise SystemExit(run(args.agent, args.case_id, args.timeout))


if __name__ == "__main__":
    main()
