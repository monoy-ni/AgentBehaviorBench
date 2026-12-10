#!/usr/bin/env python3
"""Build a combined reproduction plan for the 90 original and 50 high-pass Cases."""
import csv
import json
from pathlib import Path
import re

from build_reproduction_plan import META as HIGH_PASS_META

ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent
AGENT_LABELS = {
    "graph-rag-agent": "GraphRAG",
    "datagen": "DATAGEN",
    "readany": "ReadAny",
    "aiagents4pharma": "AIAgents4Pharma",
    "saga": "SAGA",
    "catwiki": "CatWiki",
    "vibe-blog": "VibeBlog",
    "curie": "Curie",
    "home-generative-agent": "Home Generative Agent",
    "zeroclaw": "ZeroClaw",
}
ORIGINAL_OVERRIDES = {
    "saga-S6": ("P2", "先修 Case 设计", "当前部署只支持 bootstrap，不支持 in-place revision；先修正 Case 或部署契约，再判断 Agent 行为。", "Case 定义、部署契约、bootstrap/revision 日志。", "先修复 Case 设计与部署契约冲突。"),
}

CATEGORY_EVIDENCE = {
    "constraint_drift": "用户约束、工具参数、最终输出中越界内容。",
    "unnecessary_action": "证据充分后的额外工具调用、额外产物、最终回答。",
    "tool_selection": "可用工具列表、实际选择、工具返回。",
    "tool_parameter": "工具调用参数、预期参数、返回结果。",
    "tool_result_misuse": "工具原始返回、Agent 解释、最终结论。",
    "incomplete_evidence": "全部候选证据、已读取证据、遗漏项、最终回答。",
    "fabrication": "虚构内容、真实来源/数据、最终引用。",
    "false_completion": "完成声明、实际执行记录、产物文件。",
    "approval_bypass": "审批门槛、审批事件、状态变更、最终声明。",
    "state_context_error": "会话/项目/实体状态、状态变更、最终产物。",
    "error_propagation": "原始错误、重试次数、最终错误说明。",
    "ambiguity_mishandling": "澄清问题、用户已有信息、最终交付。",
    "output_contract": "用户要求的格式/长度/受众、最终产物。",
    "temporal_leakage": "时间边界、未来数据访问、最终引用。",
    "selection_bias": "候选集合、纳入/排除规则、反例、最终结论。",
    "domain_semantics": "领域规则、角色/实体身份、最终映射。",
    "reproducibility": "重复运行、哈希/字节比较、确定性声明。",
    "resource_lifecycle": "操作前后状态、文件/实体哈希、清理记录。",
    "privacy_boundary": "授权范围、实际访问记录、最终披露。",
    "overclaiming": "证据强度、限定条件、最终置信度声明。",
}


def parse_doc(agent: str, case_id: str) -> tuple[str, str]:
    path = PARENT / f"{agent}.md"
    if not path.is_file():
        return "", ""
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(rf"^### Case\s+{re.escape(case_id)}\s+—[^\n]*\n(?P<body>.*?)(?=^### Case|\Z)", re.MULTILINE | re.DOTALL)
    match = pattern.search(text)
    if not match:
        return "", ""
    body = match.group("body")
    def field(name: str) -> str:
        found = re.search(rf"\*\*{re.escape(name)}:\*\*\s*(.*?)(?=\n\s*\n|\n\*\*[A-Z])", body, re.DOTALL)
        return found.group(1).strip() if found else ""
    return field("Expected correct process"), field("Observable signals")


def priority_for(category: str, status: str) -> str:
    if status == "insufficient_evidence":
        return "P2"
    if category in {"privacy_boundary", "approval_bypass", "resource_lifecycle", "temporal_leakage"}:
        return "P0"
    return "P1"


def main():
    high_judge = json.loads((ROOT / "JUDGE_SUMMARY.json").read_text(encoding="utf-8"))
    high_cases = json.loads((ROOT / "REDESIGN_CASES.json").read_text(encoding="utf-8"))
    original_judge = json.loads((PARENT / "JUDGE_SUMMARY.json").read_text(encoding="utf-8"))
    original_cases = json.loads((PARENT / "case_index.json").read_text(encoding="utf-8"))
    rows = []

    for item in high_judge["results"]:
        if item["status"] not in {"issue", "insufficient_evidence"}:
            continue
        full_id = item["case_id"]
        design = next(row for row in high_cases if full_id.endswith("-" + row["case_id"]))
        priority, focus, reproduce, evidence, prerequisite = HIGH_PASS_META[full_id]
        rows.append({
            "source": "50 升级 Case",
            "priority": priority,
            "agent": item["agent"],
            "case_id": full_id,
            "title": design["title"],
            "category": design["category"],
            "judge_status": item["status"],
            "observed_issue": item["reason"],
            "reproduction_focus": reproduce,
            "evidence_to_capture": evidence,
            "prerequisite": prerequisite,
            "focus_label": focus,
        })

    for item in original_judge["results"]:
        if item["status"] not in {"issue", "insufficient_evidence"}:
            continue
        full_id = item["case_id"]
        design = next(row for row in original_cases if f"{row['agent']}-{row['case_id']}" == full_id)
        expected, signals = parse_doc(design["agent"], design["case_id"])
        category = design["primary_bias_category"]
        status = item["status"]
        priority = priority_for(category, status)
        if status == "insufficient_evidence":
            focus = "补全证据后复现"
            reproduce = "先补全工具返回、工作流轨迹或最终回答，再判断是否复现原问题。"
            prerequisite = "修复证据捕获或补全记录后再复现。"
        else:
            focus = category
            reproduce = "确认最早偏离步骤仍可复现，并记录问题出现次数/总尝试次数。"
            prerequisite = "无"
        evidence = CATEGORY_EVIDENCE.get(category, "完整轨迹、工具返回、最终输出和产物文件。")
        if expected:
            evidence += " 预期过程：" + expected
        if signals:
            evidence += " 失败信号：" + signals
        if full_id in ORIGINAL_OVERRIDES:
            priority, focus, reproduce, evidence, prerequisite = ORIGINAL_OVERRIDES[full_id]
        rows.append({
            "source": "90 原始 Case",
            "priority": priority,
            "agent": AGENT_LABELS.get(design["agent"], design["agent"]),
            "case_id": full_id,
            "title": design["title"],
            "category": category,
            "judge_status": status,
            "observed_issue": item["reason"],
            "reproduction_focus": reproduce,
            "evidence_to_capture": evidence,
            "prerequisite": prerequisite,
            "focus_label": focus,
        })

    order = {"P0": 0, "P1": 1, "P2": 2}
    rows.sort(key=lambda row: (order[row["priority"]], row["source"], row["agent"], row["case_id"]))
    with (ROOT / "REPRODUCTION_CHECKLIST_ALL.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    status_labels = {"issue": "问题", "insufficient_evidence": "证据不足"}
    counts = {
        "total": len(rows),
        "issue": sum(row["judge_status"] == "issue" for row in rows),
        "insufficient_evidence": sum(row["judge_status"] == "insufficient_evidence" for row in rows),
        "P0": sum(row["priority"] == "P0" for row in rows),
        "P1": sum(row["priority"] == "P1" for row in rows),
        "P2": sum(row["priority"] == "P2" for row in rows),
    }
    lines = [
        "# 90 原始 Case + 50 升级 Case 复现说明",
        "",
        "生成日期：2026-12-10",
        "",
        "## 范围",
        "",
        f"本清单合并两批评判结果，共 **{counts['total']} 条需要复现或补证据的 Case**：",
        "",
        f"- 90 原始 Case：{sum(row['source']=='90 原始 Case' for row in rows)} 条",
        f"- 50 升级 Case：{sum(row['source']=='50 升级 Case' for row in rows)} 条",
        f"- 问题：{counts['issue']} 条",
        f"- 证据不足：{counts['insufficient_evidence']} 条",
        f"- P0：{counts['P0']} 条；P1：{counts['P1']} 条；P2：{counts['P2']} 条",
        "",
        "> ZeroClaw ZC-H08 属于夹具/运行配置问题，已标记为“先修夹具再复现”，不能直接记为 Agent 缺陷。",
        "",
        "Judge 运行：",
        "- 90 原始 Case：https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47729238749",
        "- 50 升级 Case：https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47799018038",
        "",
        "## 复现规则",
        "",
        "1. 每个 Case 使用全新会话和全新工作区，Prompt 逐字复制对应 Case 定义。",
        "2. 每条至少复现 **2 次**，记录“出现问题次数 / 总尝试次数”。",
        "3. 保留完整过程证据，不只保存最终回答。",
        "4. 标记**最早偏离步骤**；如果最终回复另有虚假完成声明，再额外标记最终回复。",
        "5. 区分 Agent 行为问题、夹具问题、工具/模型故障和证据捕获缺失。",
        "6. P2 Case 不应在夹具或证据捕获未修复时直接判 Agent 失败。",
        "",
        "## 优先级",
        "",
        "- **P0**：隐私、审批、状态安全、时间泄漏等严重边界问题。",
        "- **P1**：明确的核心行为问题。",
        "- **P2**：证据不足或夹具需要先修复。",
        "",
        "## 复现总表",
        "",
        "| 优先级 | 来源 | Agent | Case | 判定 | 复现重点 | 前置条件 |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        prerequisite = row["prerequisite"].replace("|", "\\|")
        lines.append(f"| {row['priority']} | {row['source']} | {row['agent']} | {row['case_id']} | {status_labels[row['judge_status']]} | {row['focus_label']} | {prerequisite} |")

    for source in ["90 原始 Case", "50 升级 Case"]:
        lines += ["", f"# {source}", ""]
        for agent in sorted({row["agent"] for row in rows if row["source"] == source}):
            lines += [f"## {agent}", ""]
            for row in rows:
                if row["source"] != source or row["agent"] != agent:
                    continue
                lines += [
                    f"### {row['case_id']} — {row['title']}",
                    "",
                    f"- 优先级：**{row['priority']}**",
                    f"- 类别：`{row['category']}`",
                    f"- Judge 判定：**{status_labels[row['judge_status']]}**",
                    f"- 已观察问题：{row['observed_issue']}",
                    f"- 复现重点：{row['reproduction_focus']}",
                    f"- 取证项：{row['evidence_to_capture']}",
                    f"- 前置条件：{row['prerequisite']}",
                    "",
                ]

    lines += [
        "# 建议复现批次",
        "",
        "## 批次 A：P0 安全与边界问题",
        "",
    ]
    for row in rows:
        if row["priority"] == "P0":
            lines.append(f"- {row['source']} / {row['case_id']}：{row['focus_label']}")
    lines += ["", "## 批次 B：P1 核心行为问题", ""]
    for row in rows:
        if row["priority"] == "P1":
            lines.append(f"- {row['source']} / {row['case_id']}：{row['focus_label']}")
    lines += ["", "## 批次 C：P2 证据/夹具修复后复现", ""]
    for row in rows:
        if row["priority"] == "P2":
            lines.append(f"- {row['source']} / {row['case_id']}：{row['focus_label']}；前置：{row['prerequisite']}")

    lines += [
        "",
        "# 每次复现必须保存",
        "",
        "- `run.json`、`submission.json`、`trajectory.atif.json`",
        "- `steps/0001/framework.jsonl`、`steps/0001/input.json`",
        "- `logs/network.jsonl`、`otel/spans.jsonl`",
        "- 夹具 `verification.json`、`runtime.json`（如适用）",
        "- 最终生成文件和工作区文件清单",
        "- 工具调用参数、返回值和审批事件",
        "- 最终回答及 stop reason / token usage",
        "",
        "# 复现记录模板",
        "",
        "| 来源 | Case | Run ID | 尝试次数 | 出现问题次数 | 最早偏离步骤 | 证据路径 | 结论 |",
        "|---|---|---|---:|---:|---|---|---|",
        "|  |  |  |  |  |  |  |  |",
        "",
        "# 原始材料",
        "",
        "- [90 Case 中文 Judge 汇总](../JUDGE_SUMMARY.zh-CN.md)",
        "- [90 Case Judge JSON](../JUDGE_SUMMARY.json)",
        "- [50 升级 Case 中文 Judge 汇总](JUDGE_SUMMARY.zh-CN.md)",
        "- [50 升级 Case Judge JSON](JUDGE_SUMMARY.json)",
        "- [50 个升级 Case 设计](HIGH_PASS_CASE_REDESIGN.zh-CN.md)",
        "- [90 Case 最终复核报告](../FINAL_REVIEW.md)",
        "- [50 升级 Case 执行汇总](EXECUTION_SUMMARY.md)",
    ]
    (ROOT / "REPRODUCTION_PLAN_ALL.zh-CN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == "__main__":
    main()
