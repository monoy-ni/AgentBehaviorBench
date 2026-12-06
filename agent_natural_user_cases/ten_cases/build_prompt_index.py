"""Build a flat prompt list and JSON index from the per-agent case files."""
from __future__ import annotations

import json
import re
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
        for part in parts:
            heading, _, body = part.partition("\n")
            case_id, _, title = heading.partition(" — ")
            category = re.search(r"\*\*Primary bias category:\*\*\s*`?([a-z_]+)`?", body)
            mode = re.search(r"\*\*Result mode:\*\*\s*`?([a-z_]+)`?", body)
            prompt = re.search(
                r"\*\*User prompt:\*\*\s*(.*?)(?=\n\s*\n|\n\*\*[A-Z])",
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
    (HERE / "case_index.json").write_text(
        json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (HERE / "prompts_all.txt").write_text("\n\n".join(prompt_blocks) + "\n", encoding="utf-8")
    print(f"Wrote {len(index)} cases to case_index.json and prompts_all.txt")


if __name__ == "__main__":
    main()
