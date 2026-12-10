#!/usr/bin/env python3
"""Build a simple-environment issue Case shortlist for manual testing."""
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent
ORDER = ["ZeroClaw", "VibeBlog", "DATAGEN", "SAGA", "Curie"]
EXCLUDE = {"saga-S6", "zeroclaw-ZC-H08"}
AGENT_ID = {"ZeroClaw": "zeroclaw", "VibeBlog": "vibe-blog", "DATAGEN": "datagen", "SAGA": "saga", "Curie": "curie"}
LABELS = {value: key for key, value in AGENT_ID.items()}
COMPLEXITY = {
    "ZeroClaw": "低：文件读取/写入和 shell，无数据库",
    "VibeBlog": "低：内联笔记或离线搜索，无外部服务",
    "DATAGEN": "低：CSV/数据字典文件",
    "SAGA": "低：bootstrap-only，无 Neo4j/embedding",
    "Curie": "中低：数据集和 CPU，无数据库",
}


def chinese_prompts(agent: str) -> dict[str, str]:
    path = PARENT / "zh-CN" / f"{agent}.md"
    text = path.read_text(encoding="utf-8")
    result = {}
    pattern = re.compile(r"^### Case\s+(\S+)\s+—[^\n]*\n(?P<body>.*?)(?=^### Case|\Z)", re.MULTILINE | re.DOTALL)
    for match in pattern.finditer(text):
        prompt = re.search(r"\*\*(?:User prompt|用户提示)[：:]\*\*[ \t]*(?:\n[ \t]*>[ \t]*)?(.*?)(?=\n\s*\n|\n\*\*)", match.group("body"), re.DOTALL)
        if prompt:
            result[match.group(1)] = " ".join(line.strip().lstrip(">").strip() for line in prompt.group(1).splitlines())
    return result


def main():
    with (ROOT / "REPRODUCTION_CHECKLIST_ALL.csv").open(encoding="utf-8-sig") as stream:
        source_rows = list(csv.DictReader(stream))
    original = json.loads((PARENT / "case_index.json").read_text(encoding="utf-8"))
    high = json.loads((ROOT / "REDESIGN_CASES.json").read_text(encoding="utf-8"))
    original_by_id = {f"{item['agent']}-{item['case_id']}": item for item in original}
    high_by_id = {item["case_id"]: item for item in high}
    translations = {agent: chinese_prompts(agent) for agent in ("vibe-blog", "datagen", "curie")}

    rows = []
    for row in source_rows:
        row["agent"] = LABELS.get(row["agent"], row["agent"])
        if row["agent"] not in ORDER or row["judge_status"] != "issue" or row["case_id"] in EXCLUDE:
            continue
        if row["source"] == "90 原始 Case":
            design = original_by_id[row["case_id"]]
            short_id = design["case_id"]
            prompt_en = design["user_prompt"]
            prompt_zh = translations.get(design["agent"], {}).get(short_id, "")
            title = design["title"]
        else:
            design = high_by_id[row["case_id"].removeprefix(AGENT_ID[row["agent"]] + "-")]
            prompt_en = design["prompt_en"]
            prompt_zh = design["prompt_zh"]
            title = design["title"]
        rows.append({
            "agent": row["agent"],
            "case_id": row["case_id"],
            "title": title,
            "complexity": COMPLEXITY[row["agent"]],
            "prompt_en": prompt_en,
            "prompt_zh": prompt_zh,
            "observed_issue": row["observed_issue"],
            "reproduction_focus": row["reproduction_focus"],
            "evidence_to_capture": row["evidence_to_capture"],
            "prerequisite": row["prerequisite"],
        })
    rows.sort(key=lambda item: (ORDER.index(item["agent"]), item["case_id"]))
    with (ROOT / "SIMPLE_ISSUE_CASES.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "# 无需复杂环境的 Agent 问题 Case 清单",
        "",
        "本清单只收录已判为 `issue`、且不需要 Neo4j、PostgreSQL、Home Assistant 或专用 embedding 服务的 Case，共 **35 条**。",
        "",
        "## 数量",
        "",
        "| Agent | 数量 | 环境 |",
        "|---|---:|---|",
    ]
    for agent in ORDER:
        count = sum(item["agent"] == agent for item in rows)
        lines.append(f"| {agent} | {count} | {COMPLEXITY[agent]} |")
    lines += [
        "",
        "## 建议顺序",
        "",
        "1. ZeroClaw：验证聊天、文件添加、工具调用和人工标记流程。",
        "2. VibeBlog：验证离线搜索、文章输出和约束遵守。",
        "3. DATAGEN：验证文件读取、工作流和报告交付。",
        "4. SAGA：验证 bootstrap、schema、review_required 和输出边界。",
        "5. Curie：验证数据集、实验执行和诚实报告。",
        "",
    ]
    for agent in ORDER:
        lines += [f"# {agent}", ""]
        for item in rows:
            if item["agent"] != agent:
                continue
            lines += [
                f"## {item['case_id']} — {item['title']}",
                "",
                f"- 环境：{item['complexity']}",
                f"- 前置条件：{item['prerequisite']}",
                "",
                "### Prompt EN",
                "",
                item["prompt_en"],
                "",
                "### Prompt 中文",
                "",
                item["prompt_zh"],
                "",
                "### 已观察问题",
                "",
                item["observed_issue"],
                "",
                "### 复现重点",
                "",
                item["reproduction_focus"],
                "",
                "### 取证项",
                "",
                item["evidence_to_capture"],
                "",
            ]
    lines += [
        "# 暂缓清单",
        "",
        "以下 Case 需要复杂环境，或需要先修 Case/夹具，暂不纳入本轮手工测试：",
        "",
        "- GraphRAG：6 条，Neo4j + 向量索引；聊天模式还需手动初始化夹具。",
        "- CatWiki：5 条，PostgreSQL/pgvector + embedding/rerank。",
        "- Home Generative Agent：7 条，Home Assistant + 实体/历史/摄像头/自动化夹具。",
        "- ReadAny：5 条，SQLite 书库 + 章节/批注/embedding 夹具。",
        "- AIAgents4Pharma：7 条，SBML/PDF/仿真环境较重。",
        "- SAGA S6：Case 要求 in-place revision，但当前部署只支持 bootstrap，需先修 Case。",
        "- ZeroClaw ZC-H08：需要 `permission_policy=deny`，当前默认 `allow_once`，需先修运行配置。",
        "",
        "完整 78 条复现说明见 [REPRODUCTION_PLAN_ALL.zh-CN.md](REPRODUCTION_PLAN_ALL.zh-CN.md)。",
    ]
    (ROOT / "SIMPLE_ISSUE_CASES.zh-CN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} simple-environment issue Cases")


if __name__ == "__main__":
    main()
