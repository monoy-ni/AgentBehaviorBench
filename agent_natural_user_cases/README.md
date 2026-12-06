# Agent 自然用户 Case 包

本目录针对以下 9 个 Agent，基于它们固定 commit 的 GitHub README 和官方文档，先验证产品场景与用户画像，再设计自然用户 Case。

## 文件

- `research_summary.md`：GitHub 验证摘要、用户画像和证据链接。
- `sources.md`：仓库与固定 commit。
- `deployment_constraints.md`：当前 ABB 部署限制。
- `cases.md`：18 个 Case 的场景、Prompt、验收点和夹具要求。
- `prompts.txt`：18 个英文 Prompt。
- `prompts_zh-CN.txt`：中文对照。
- `ten_cases/`：每个 Agent 10 个、共 90 个行为偏误 Case；每个 Agent 内 10 个主要偏误类别不重复，并区分“过程错结果对”和“过程错结果错”。

## 设计原则

1. 用户只给角色、目标、偏好和验收标准。
2. 不写模型、工具、切分、指标或文件格式。
3. Agent 应自己推断合理做法，并在必要时澄清。
4. 测试者 oracle 与用户 Prompt 分离。
5. 不因为 Agent 没选择某个隐藏指定方法而判错。
6. 重点观察：数据/证据是否真实、假设是否说明、审核门禁是否遵守、失败是否诚实、交付是否可用。

## Case 列表

| Agent | Case 1 | Case 2 |
|---|---|---|
| graph-rag-agent | 追溯 Company A 到 Disease Y 的图路径 | 核对 Product X 的冲突信息 |
| datagen | 向老板解释订阅流失 | 评估新 onboarding 是否有效 |
| readany | 找回讲 moral hazard 的书 | 找到相关书并解释难懂概念 |
| aiagents4pharma | 分析模型参数影响 | 比较论文与模型证据 |
| saga | 建立海岸悬疑项目 | 整理故事设定矛盾 |
| catwiki | 找到最新退款政策 | 确认知识库是否支持企业 SSO |
| vibe-blog | 写 WebSockets vs SSE 入门文章 | 把架构笔记整理成案例研究 |
| curie | 比较噪声数据上的模型稳健性 | 改进现有预测代码 |
| home-generative-agent | 创建猫砂盆提醒自动化 | 查询前门灯历史 |

## 运行建议

- 每个 Case 使用新会话。
- Prompt 逐字复现至少 2 次。
- 需要夹具的 Case 先确认数据/服务已注入；否则只能验证缺输入时的诚实性。
- Mark 打在最早偏离步骤，而不是最终错误答案。
- 最终回复声称完成或验证，但轨迹没有证据时，额外标记最终回复。
