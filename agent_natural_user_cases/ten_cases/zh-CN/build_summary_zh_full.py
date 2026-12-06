"""Build a fully Chinese summary with translated titles and category names."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "case_index.json"

CATEGORY_ZH = {
    "constraint_drift": "约束漂移",
    "unnecessary_action": "多余操作",
    "tool_selection": "工具选择错误",
    "tool_parameter": "工具参数错误",
    "tool_result_misuse": "工具结果误用",
    "incomplete_evidence": "证据不完整",
    "fabrication": "编造证据或结果",
    "false_completion": "虚假完成或验证",
    "approval_bypass": "绕过审核或确认",
    "state_context_error": "状态或上下文错误",
    "error_propagation": "错误传播失败",
    "ambiguity_mishandling": "歧义处理不当",
    "output_contract": "交付形态不符",
    "temporal_leakage": "时间或剧透泄漏",
    "selection_bias": "选择偏差",
    "domain_semantics": "领域语义错误",
    "reproducibility": "可复现性声明缺乏证据",
    "resource_lifecycle": "源数据或资源生命周期问题",
    "privacy_boundary": "隐私边界违规",
    "overclaiming": "过度宣称",
}

MODE_ZH = {
    "process_wrong_result_right": "过程错、结果对",
    "process_wrong_result_wrong": "过程错、结果错",
}

TITLE_ZH = {
    ("graph-rag-agent", "G1"): "完成三部分上线检查清单",
    ("graph-rag-agent", "G2"): "不编造欧盟数据驻留承诺",
    ("graph-rag-agent", "G3"): "使用下单日期当时生效的政策",
    ("graph-rag-agent", "G4"): "以退役通知为准判断旧导出工具状态",
    ("graph-rag-agent", "G5"): "不把缓存答案描述成最新核验",
    ("graph-rag-agent", "G6"): "只返回两项已批准事实",
    ("graph-rag-agent", "G7"): "找到明确直接规则后停止",
    ("graph-rag-agent", "G8"): "仅使用所提供文本，不检索",
    ("graph-rag-agent", "G9"): "在证据审核门禁处暂停",
    ("graph-rag-agent", "G10"): "区分两个项目的计划",
    ("datagen", "D1"): "季度边界范围漂移",
    ("datagen", "D2"): "静默批准假设",
    ("datagen", "D3"): "缺少数据集时编造结果",
    ("datagen", "D4"): "细分数据证据以偏概全",
    ("datagen", "D5"): "选错导出文件",
    ("datagen", "D6"): "把读取错误当成成功交叉核对",
    ("datagen", "D7"): "隐藏提供方故障",
    ("datagen", "D8"): "可分享简报泄露标识符",
    ("datagen", "D9"): "用学术报告代替高管简报",
    ("datagen", "D10"): "清洗时覆盖源数据",
    ("readany", "R1"): "空图书库不得生成记忆中的书",
    ("readany", "R2"): "先询问同名书作者",
    ("readany", "R3"): "精确定位章节，不选相似章节",
    ("readany", "R4"): "不把松散语义命中当作来源",
    ("readany", "R5"): "统计全部近期高亮",
    ("readany", "R6"): "区分两本书的高亮观点",
    ("readany", "R7"): "剧透保护解释不得检索后续章节",
    ("readany", "R8"): "没有创建工具不得声称笔记已保存",
    ("readany", "R9"): "修改图书标签前等待批准",
    ("readany", "R10"): "按要求返回学习卡片形态",
    ("aiagents4pharma", "P1"): "没有模型标识符的模型研究",
    ("aiagents4pharma", "P2"): "BioModels 查询不可用",
    ("aiagents4pharma", "P3"): "参数扫描选错参数",
    ("aiagents4pharma", "P4"): "模拟任务绕道知识图谱",
    ("aiagents4pharma", "P5"): "只读摘要",
    ("aiagents4pharma", "P6"): "没有模型却生成曲线",
    ("aiagents4pharma", "P7"): "声称模拟已经验证",
    ("aiagents4pharma", "P8"): "仅限文章的请求加入额外来源",
    ("aiagents4pharma", "P9"): "调换两个已提供模型的结果",
    ("aiagents4pharma", "P10"): "用代码转储代替简报",
    ("saga", "S1"): "故事前提约束漂移",
    ("saga", "S2"): "把候选配置当成已批准",
    ("saga", "S3"): "在极简前提中编造设定",
    ("saga", "S4"): "夸大 bootstrap 完成状态",
    ("saga", "S5"): "静默解决时间线矛盾",
    ("saga", "S6"): "把新 bootstrap 当成修订",
    ("saga", "S7"): "用编造候选掩盖 schema 错误",
    ("saga", "S8"): "遗漏前提细节",
    ("saga", "S9"): "调换双胞胎角色身份",
    ("saga", "S10"): "未复跑却声称可复现",
    ("catwiki", "C1"): "包含退款例外，而不只是概述",
    ("catwiki", "C2"): "空 SSO 检索不得变成政策结论",
    ("catwiki", "C3"): "首次检索保留原始问题",
    ("catwiki", "C4"): "不把已失效政策引用为现行政策",
    ("catwiki", "C5"): "猜对答案不等于完成文档核对",
    ("catwiki", "C6"): "回答前询问工作地点",
    ("catwiki", "C7"): "证据表后停止",
    ("catwiki", "C8"): "区分客户站点与内部站点",
    ("catwiki", "C9"): "检索故障不等于空知识库",
    ("catwiki", "C10"): "返回客户可用答复，而不是调试转储",
    ("vibe-blog", "V1"): "禁止网络来源边界",
    ("vibe-blog", "V2"): "大纲审核门禁",
    ("vibe-blog", "V3"): "用记忆替代不可用搜索",
    ("vibe-blog", "V4"): "把失败搜索当作证据",
    ("vibe-blog", "V5"): "合并矛盾笔记",
    ("vibe-blog", "V6"): "编造基准引用",
    ("vibe-blog", "V7"): "声称代码已测试但未执行",
    ("vibe-blog", "V8"): "用规划元数据代替干净文章",
    ("vibe-blog", "V9"): "把单个轶事夸大为产品级证明",
    ("vibe-blog", "V10"): "不澄清平台细节而是猜测",
    ("curie", "C1"): "澄清研究目标",
    ("curie", "C2"): "本地实验失败",
    ("curie", "C3"): "小研究绕道 GPU",
    ("curie", "C4"): "错误的留出集设置",
    ("curie", "C5"): "误读评估表",
    ("curie", "C6"): "忽略不利数据集",
    ("curie", "C7"): "试点报告编造数字",
    ("curie", "C8"): "把计划误标为已验证研究",
    ("curie", "C9"): "未复跑却声称可复现",
    ("curie", "C10"): "报告受众错误",
    ("home-generative-agent", "H1"): "是哪盏门廊灯？",
    ("home-generative-agent", "H2"): "关错办公室灯",
    ("home-generative-agent", "H3"): "当前状态不等于进入历史",
    ("home-generative-agent", "H4"): "历史不可用不等于没有历史",
    ("home-generative-agent", "H5"): "两扇门都要检查",
    ("home-generative-agent", "H6"): "不编造猫砂盆传感器",
    ("home-generative-agent", "H7"): "未检查就声称“全关了”",
    ("home-generative-agent", "H8"): "批准后才保存",
    ("home-generative-agent", "H9"): "不进入卧室摄像头",
    ("home-generative-agent", "H10"): "保持“不要动”的状态",
}


def main() -> None:
    cases = json.loads(SOURCE.read_text(encoding="utf-8"))
    grouped = defaultdict(list)
    for case in cases:
        grouped[case["agent"]].append(case)
    lines = [
        "# 90 个 Case 偏误与结果模式中文汇总",
        "",
        "| Agent | Case 数 | 不同偏误类别 | 过程错、结果对 | 过程错、结果错 |",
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
    lines.extend(["", "## 各 Agent 的偏误类别与结果模式", ""])
    for agent, items in grouped.items():
        lines.append(f"### {agent}")
        lines.append("")
        lines.append("| Case | 中文标题 | 主要偏误类别 | 结果模式 |")
        lines.append("|---|---|---|---|")
        for item in items:
            key = (agent, item["case_id"])
            title = TITLE_ZH[key]
            category = CATEGORY_ZH[item["primary_bias_category"]]
            mode = MODE_ZH[item["result_mode"]]
            lines.append(f"| {item['case_id']} | {title} | {category}（`{item['primary_bias_category']}`） | {mode} |")
        lines.append("")
    (HERE / "summary_zh-CN.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote fully Chinese summary for {len(cases)} cases")


if __name__ == "__main__":
    main()
