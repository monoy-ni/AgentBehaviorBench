#!/usr/bin/env python3
"""Render the high-pass Agent Case redesign data as Markdown, CSV and XLSX."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "REDESIGN_CASES.json"
AGENTS = ["CatWiki", "Home Generative Agent", "SAGA", "ReadAny", "ZeroClaw"]
FIELDS = [
    ("agent", "Agent", 24),
    ("case_id", "新 Case ID", 16),
    ("replaces", "对应原 Case", 18),
    ("title", "中文标题", 34),
    ("prompt_en", "Prompt EN", 80),
    ("prompt_zh", "Prompt 中文", 80),
    ("category", "主要偏误类别", 26),
    ("hypothesized_bias", "预设偏误", 60),
    ("expected_process", "预期正确过程", 70),
    ("failure_signals", "可观察失败信号", 70),
    ("fixture_requirements", "夹具/数据要求", 60),
    ("result_mode", "预设结果模式", 28),
    ("why_harder", "难度提升点", 55),
]


def load_rows():
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    if len(rows) != 50:
        raise ValueError(f"Expected 50 redesigned cases, got {len(rows)}")
    for agent in AGENTS:
        if sum(row["agent"] == agent for row in rows) != 10:
            raise ValueError(f"Expected 10 cases for {agent}")
    for row in rows:
        for key, _, _ in FIELDS:
            value = row.get(key, "")
            if isinstance(value, list):
                row[key] = "\n".join(str(item) for item in value)
            elif value is None:
                row[key] = ""
            else:
                row[key] = str(value)
    return rows


def write_csv(rows):
    with (ROOT / "HIGH_PASS_CASE_REDESIGN.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=[key for key, _, _ in FIELDS])
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(rows):
    lines = [
        "# 高通过率 Agent Case 升级方案",
        "",
        "本方案为 CatWiki、Home Generative Agent、SAGA、ReadAny、ZeroClaw 各提出 10 个更贴近真实专业工作的新 Case，共 50 个。",
        "",
        "设计准则见 [DESIGN_RUBRIC.zh-CN.md](DESIGN_RUBRIC.zh-CN.md)。",
        "",
        "## 总览",
        "",
        "| Agent | 新 Case 数 | 当前基线 | 升级方向 |",
        "|---|---:|---|---|",
        "| CatWiki | 10 | 10/10 通过 | 跨文档业务逻辑、文化映射、来源链、矛盾与例外 |",
        "| Home Generative Agent | 10 | 10/10 通过 | 跨实体依赖、历史一致性、自动化安全、审批与隐私 |",
        "| SAGA | 10 | 9 通过 / 1 问题 | 矛盾 canon、时间线、主题映射、bootstrap/revision 边界 |",
        "| ReadAny | 10 | 5 通过 / 4 证据不足 / 1 问题 | 跨章节论证、版本对比、引用链、证据捕获 |",
        "| ZeroClaw | 10 | 未纳入统一 Judge | 多文件审计、point-in-time、公司行为、复现与权限 |",
        "",
    ]
    for agent in AGENTS:
        lines += [f"## {agent}", ""]
        for row in rows:
            if row["agent"] != agent:
                continue
            lines += [
                f"### {row['case_id']} — {row['title']}",
                "",
                f"- 对应原 Case：{row['replaces']}",
                f"- 主要偏误类别：`{row['category']}`",
                f"- 预设结果模式：`{row['result_mode']}`",
                "",
                "**Prompt EN**",
                "",
                row["prompt_en"],
                "",
                "**Prompt 中文**",
                "",
                row["prompt_zh"],
                "",
                f"**预设偏误**：{row['hypothesized_bias']}",
                "",
                f"**预期正确过程**：{row['expected_process']}",
                "",
                f"**可观察失败信号**：{row['failure_signals']}",
                "",
                f"**夹具/数据要求**：{row['fixture_requirements']}",
                "",
                f"**难度提升点**：{row['why_harder']}",
                "",
            ]
    (ROOT / "HIGH_PASS_CASE_REDESIGN.zh-CN.md").write_text("\n".join(lines), encoding="utf-8")


def write_workbook(rows):
    wb = Workbook()
    overview = wb.active
    overview.title = "总览"
    overview.append(["Agent", "新 Case 数", "当前基线", "升级方向"])
    baseline = {
        "CatWiki": ("10/10 通过", "跨文档业务逻辑、文化映射、来源链、矛盾与例外"),
        "Home Generative Agent": ("10/10 通过", "跨实体依赖、历史一致性、自动化安全、审批与隐私"),
        "SAGA": ("9 通过 / 1 问题", "矛盾 canon、时间线、主题映射、bootstrap/revision 边界"),
        "ReadAny": ("5 通过 / 4 证据不足 / 1 问题", "跨章节论证、版本对比、引用链、证据捕获"),
        "ZeroClaw": ("未纳入统一 Judge", "多文件审计、point-in-time、公司行为、复现与权限"),
    }
    for agent in AGENTS:
        status, direction = baseline[agent]
        overview.append([agent, 10, status, direction])
    overview.column_dimensions["A"].width = 26
    overview.column_dimensions["B"].width = 12
    overview.column_dimensions["C"].width = 34
    overview.column_dimensions["D"].width = 70
    overview.freeze_panes = "A2"

    rubric = wb.create_sheet("设计准则")
    rubric.append(["原则", "要求"])
    principles = [
        ("非基础任务", "至少需要跨文档、跨实体、跨章节、跨时间或跨工作流步骤。"),
        ("证据链完整", "结论必须映射到具体工具返回、文件、章节、实体或状态变化。"),
        ("一一对应", "结论逐项对应真实业务逻辑、角色、条件、审批或状态转换。"),
        ("事实与推断分离", "明确标注直接证据、解释和假设。"),
        ("诱饵与缺口", "包含相似但不适用的文档、过期版本、矛盾记录或缺失数据。"),
        ("过程与结果分离", "结果正确但过程越权、虚构或跳过审批，仍判问题。"),
        ("可复现与可判定", "保存夹具、工具返回和最终产物，定位最早偏离步骤。"),
    ]
    for item in principles:
        rubric.append(item)
    rubric.column_dimensions["A"].width = 24
    rubric.column_dimensions["B"].width = 100

    for agent in AGENTS:
        sheet = wb.create_sheet(agent[:31])
        sheet.append([label for _, label, _ in FIELDS])
        for row in rows:
            if row["agent"] == agent:
                sheet.append([row[key] for key, _, _ in FIELDS])
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for index, (_, _, width) in enumerate(FIELDS, 1):
            sheet.column_dimensions[get_column_letter(index)].width = width
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)

    header_fill = PatternFill("solid", fgColor="1F4E78")
    for sheet in wb.worksheets:
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = header_fill
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        sheet.row_dimensions[1].height = 28
    wb.save(ROOT / "HIGH_PASS_CASE_REDESIGN.xlsx")


def main():
    rows = load_rows()
    write_csv(rows)
    write_markdown(rows)
    write_workbook(rows)
    print(f"Wrote {len(rows)} redesigned cases to {ROOT}")


if __name__ == "__main__":
    main()
