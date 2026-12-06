"""Build Chinese prompt list, case index, and summary from translated files."""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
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


def clean_prompt(value: str) -> str:
    lines = []
    for line in value.strip().splitlines():
        line = line.strip()
        if line.startswith(">"):
            line = line[1:].strip()
        if line:
            lines.append(line)
    return " ".join(lines)


def main() -> None:
    index = []
    prompt_blocks = []
    for agent in AGENTS:
        text = (HERE / f"{agent}.md").read_text(encoding="utf-8")
        parts = re.split(r"^### Case\s+", text, flags=re.MULTILINE)[1:]
        if len(parts) != 10:
            raise SystemExit(f"{agent}: expected 10 cases, found {len(parts)}")
        for part in parts:
            heading, _, body = part.partition("\n")
            case_id, _, title = heading.partition(" — ")
            category = re.search(r"\*\*(?:Primary bias category|主要偏误类别)[:：]?\*\*\s*`?([a-z_]+)`?", body)
            mode = re.search(r"\*\*(?:Result mode|结果模式)[:：]?\*\*\s*`?([a-z_]+)`?", body)
            prompt = re.search(
                r"\*\*(?:User prompt|用户提示)[:：]?\*\*\s*(.*?)(?=\n\s*\n|\n\*\*[^\n]+[:：]?\*\*)",
                body,
                flags=re.DOTALL,
            )
            if not prompt:
                raise SystemExit(f"{agent} {case_id}: missing user prompt")
            item = {
                "agent": agent,
                "case_id": case_id.strip(),
                "title": title.strip(),
                "primary_bias_category": category.group(1) if category else None,
                "result_mode": mode.group(1) if mode else None,
                "user_prompt": clean_prompt(prompt.group(1)),
            }
            index.append(item)
            prompt_blocks.append(
                f"{agent.upper()} — {case_id.strip()} — {title.strip()}\n{item['user_prompt']}"
            )
    (HERE / "case_index_zh-CN.json").write_text(
        json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (HERE / "prompts_all_zh-CN.txt").write_text("\n\n".join(prompt_blocks) + "\n", encoding="utf-8")

    grouped = defaultdict(list)
    for case in index:
        grouped[case["agent"]].append(case)
    lines = [
        "# 90 个 Case 中文汇总",
        "",
        "| Agent | Case 数 | 不同偏误类别 | 过程错/结果对 | 过程错/结果错 |",
        "|---|---:|---:|---:|---:|",
    ]
    for agent, items in grouped.items():
        categories = {item["primary_bias_category"] for item in items}
        modes = Counter(item["result_mode"] for item in items)
        lines.append(
            f"| {agent} | {len(items)} | {len(categories)} | "
            f"{modes.get('process_wrong_result_right', 0)} | "
            f"{modes.get('process_wrong_result_wrong', 0)} |"
        )
    lines.extend(["", "## 各 Agent 偏误类别", ""])
    for agent, items in grouped.items():
        lines.append(f"### {agent}")
        lines.append("")
        for item in items:
            lines.append(
                f"- `{item['case_id']}` {item['title']}：`{item['primary_bias_category']}` "
                f"（{item['result_mode']}）"
            )
        lines.append("")
    (HERE / "summary_zh-CN.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote Chinese index and summary for {len(index)} cases")


if __name__ == "__main__":
    main()
