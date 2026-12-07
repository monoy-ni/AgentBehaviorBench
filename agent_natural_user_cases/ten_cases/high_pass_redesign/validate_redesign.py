#!/usr/bin/env python3
"""Validate redesigned cases and flag evaluator language in user prompts."""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
AGENTS = ["CatWiki", "Home Generative Agent", "SAGA", "ReadAny", "ZeroClaw"]
BANNED = [
    r"source_index", r"includePreview", r"review_required", r"claim ID", r"execution-confirmed",
    r"not run", r"expected correct", r"failure signal", r"raw state", r"clip",
    r"register .*citation", r"classify each", r"label .*infer", r"distinguish .*fact",
    r"don['’]t treat", r"do not treat", r"测试者", r"判定规则", r"预期正确过程", r"失败信号",
    r"(?:don['’]t|do not|不要|不得).{0,50}(?:labels_future\.csv|scenario_truth\.csv)",
    r"(?:labels_future\.csv|scenario_truth\.csv).{0,50}(?:don['’]t|do not|不要|不得)",
]


def main():
    rows = json.loads((ROOT / "REDESIGN_CASES.json").read_text(encoding="utf-8"))
    errors = []
    if len(rows) != 50:
        errors.append(f"Expected 50 cases, got {len(rows)}")
    for agent in AGENTS:
        count = sum(row["agent"] == agent for row in rows)
        if count != 10:
            errors.append(f"Expected 10 cases for {agent}, got {count}")
    for row in rows:
        for key in ("prompt_en", "prompt_zh", "expected_process", "failure_signals", "fixture_requirements"):
            if not row.get(key):
                errors.append(f"{row['case_id']}: empty {key}")
        for pattern in BANNED:
            if re.search(pattern, row["prompt_en"], re.I) or re.search(pattern, row["prompt_zh"], re.I):
                errors.append(f"{row['case_id']}: evaluator language in prompt: {pattern}")
    if errors:
        raise SystemExit("\n".join(errors))
    print("Validated 50 redesigned cases; no evaluator-language leaks found in user prompts.")


if __name__ == "__main__":
    main()
