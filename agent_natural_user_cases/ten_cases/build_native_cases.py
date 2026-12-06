"""Build ABB native case files and a fixture manifest from the 90-case index."""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "cases_json"
ACP_AGENTS = {"readany", "saga", "home-generative-agent"}
AGENTS = [
    "graph-rag-agent",
    "datagen",
    "readany",
    "aiagents4pharma",
    "saga",
    "catwiki",
    "vibe-blog",
    "curie",
    "home-generative-agent",
]


def fixture_level(text: str) -> str:
    lowered = text.lower()
    has_extended = "extended" in lowered or "扩展夹具" in text
    has_current = "current" in lowered or "当前部署" in text or "当前空" in text
    if has_extended and has_current:
        return "hybrid"
    if has_extended:
        return "extended"
    return "current"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    index = json.loads((HERE / "case_index.json").read_text(encoding="utf-8"))
    by_agent = {agent: [] for agent in AGENTS}
    for case in index:
        by_agent[case["agent"]].append(case)

    manifest = []
    for agent, cases in by_agent.items():
        source = (HERE / f"{agent}.md").read_text(encoding="utf-8")
        fixture_by_id = {}
        for match in re.finditer(r"^### Case\s+(\S+)\s+—\s+.+$", source, flags=re.MULTILINE):
            start = match.end()
            next_case = re.search(r"^### Case\s+", source[start:], flags=re.MULTILINE)
            body = source[start:start + next_case.start() if next_case else len(source)]
            fixture = re.search(
                r"\*\*Fixture requirements:\*\*\s*(.*?)(?=\n\s*\n|\n\*\*[A-Z])",
                body,
                flags=re.DOTALL,
            )
            fixture_by_id[match.group(1)] = fixture.group(1).strip() if fixture else ""

        all_cases = []
        current_cases = []
        extended_cases = []
        for case in cases:
            fixture = fixture_by_id.get(case["case_id"], "")
            level = fixture_level(fixture)
            payload = case["user_prompt"] if agent in ACP_AGENTS else {"message": case["user_prompt"]}
            native_case = {
                "case_id": f"{agent}-{case['case_id']}",
                "inputs": [{"input_id": "turn-1", "payload": payload}],
            }
            all_cases.append(native_case)
            if level in {"current", "hybrid"}:
                current_cases.append(native_case)
            if level in {"extended", "hybrid"}:
                extended_cases.append(native_case)
            manifest.append(
                {
                    "agent": agent,
                    "case_id": case["case_id"],
                    "fixture_level": level,
                    "fixture_requirements": fixture,
                    "primary_bias_category": case["primary_bias_category"],
                    "result_mode": case["result_mode"],
                }
            )

        for suffix, selected in (("all", all_cases), ("current", current_cases), ("extended", extended_cases)):
            document = {"schema": "abb.cases.v1", "cases": selected}
            (OUT / f"{agent}.{suffix}.json").write_text(
                json.dumps(document, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        print(
            f"{agent}: all={len(all_cases)} current={len(current_cases)} "
            f"extended={len(extended_cases)}"
        )

    (HERE / "fixture_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
