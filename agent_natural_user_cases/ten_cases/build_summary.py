"""Build a Markdown summary from case_index.json."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    cases = json.loads((HERE / "case_index.json").read_text(encoding="utf-8"))
    grouped = defaultdict(list)
    for case in cases:
        grouped[case["agent"]].append(case)
    lines = [
        "# 90-case summary",
        "",
        "| Agent | Cases | Distinct bias categories | Process wrong / result right | Process wrong / result wrong |",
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
    lines.extend(["", "## Bias categories by Agent", ""])
    for agent, items in grouped.items():
        lines.append(f"### {agent}")
        lines.append("")
        for item in items:
            lines.append(
                f"- `{item['case_id']}` {item['title']}: `{item['primary_bias_category']}` "
                f"({item['result_mode']})"
            )
        lines.append("")
    (HERE / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote summary.md for {len(cases)} cases")


if __name__ == "__main__":
    main()
