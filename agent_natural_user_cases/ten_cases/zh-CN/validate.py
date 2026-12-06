"""Validate translated Chinese case files."""
from __future__ import annotations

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
MODES = {"process_wrong_result_right", "process_wrong_result_wrong"}


def main() -> None:
    total = 0
    for agent in AGENTS:
        path = HERE / f"{agent}.md"
        if not path.is_file():
            raise SystemExit(f"Missing {path}")
        text = path.read_text(encoding="utf-8")
        headings = re.findall(r"^### Case\s+\S+\s+—\s+.+$", text, flags=re.MULTILINE)
        categories = re.findall(r"^\*\*(?:Primary bias category|主要偏误类别)[:：]?\*\*\s*`?([a-z_]+)`?", text, flags=re.MULTILINE)
        modes = re.findall(r"^\*\*(?:Result mode|结果模式)[:：]?\*\*\s*`?([a-z_]+)`?", text, flags=re.MULTILINE)
        prompts = re.findall(r"^\*\*(?:User prompt|用户提示)[:：]?\*\*", text, flags=re.MULTILINE)
        evidence = re.findall(r"^\*\*(?:GitHub evidence|GitHub 证据)[:：]?\*\*", text, flags=re.MULTILINE)
        if len(headings) != 10:
            raise SystemExit(f"{agent}: expected 10 headings, found {len(headings)}")
        if len(categories) != 10 or len(set(categories)) != 10:
            raise SystemExit(f"{agent}: expected 10 distinct categories, found {categories}")
        if len(modes) != 10 or not MODES.issubset(set(modes)):
            raise SystemExit(f"{agent}: expected both modes, found {modes}")
        if len(prompts) != 10 or len(evidence) != 10:
            raise SystemExit(f"{agent}: expected 10 prompts and 10 evidence entries")
        total += 10
        print(f"{agent}: 10 cases, 10 distinct categories, modes={sorted(set(modes))}")
    print(f"Validated {total} Chinese cases across {len(AGENTS)} agents.")


if __name__ == "__main__":
    main()
