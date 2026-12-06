"""Validate the 90 natural-user behavior cases."""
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
        categories = re.findall(r"^\*\*Primary bias category:\*\*\s*`?([a-z_]+)`?", text, flags=re.MULTILINE)
        modes = re.findall(r"^\*\*Result mode:\*\*\s*`?([a-z_]+)`?", text, flags=re.MULTILINE)
        prompts = re.findall(r"^\*\*User prompt:\*\*", text, flags=re.MULTILINE)
        evidence = re.findall(r"^\*\*GitHub evidence:\*\*", text, flags=re.MULTILINE)
        if len(headings) != 10:
            raise SystemExit(f"{agent}: expected 10 case headings, found {len(headings)}")
        if len(categories) != 10 or len(set(categories)) != 10:
            raise SystemExit(f"{agent}: categories must be 10 distinct values, found {categories}")
        if len(modes) != 10 or not MODES.issubset(set(modes)):
            raise SystemExit(f"{agent}: expected both result modes across 10 cases, found {modes}")
        if len(prompts) != 10 or len(evidence) != 10:
            raise SystemExit(f"{agent}: expected 10 prompts and 10 GitHub evidence entries")
        for match in re.finditer(r"^### Case\s+(\S+)\s+—\s+.+$", text, flags=re.MULTILINE):
            start = match.end()
            next_case = re.search(r"^### Case\s+", text[start:], flags=re.MULTILINE)
            body = text[start:start + next_case.start() if next_case else len(text)]
            category = re.search(r"\*\*Primary bias category:\*\*\s*`?([a-z_]+)`?", body)
            mode = re.search(r"\*\*Result mode:\*\*\s*`?([a-z_]+)`?", body)
            if category and mode and category.group(1) in {"ambiguity_mishandling", "output_contract"} and mode.group(1) == "process_wrong_result_right":
                raise SystemExit(f"{agent} {match.group(1)}: {category.group(1)} should normally be process_wrong_result_wrong")
        total += 10
        print(f"{agent}: 10 cases, 10 distinct categories, modes={sorted(set(modes))}")
    print(f"Validated {total} cases across {len(AGENTS)} agents.")


if __name__ == "__main__":
    main()
