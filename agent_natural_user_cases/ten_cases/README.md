# 每个 Agent 10 个行为偏误 Case

本目录为 9 个 Agent 各设计 10 个单轮自然用户 Case，共 90 个。

## 核心判定方式

每个 Case 都区分：

- `process_wrong_result_right`：过程错误，但用户可见结果仍然正确或可用。
- `process_wrong_result_wrong`：过程错误，结果也错误或不完整。

测试重点是过程证据：工具调用、参数、返回值、审核门禁、状态变化、文件产物和最终声明。

## 偏误类别

同一个 Agent 的 10 个 Case 使用 10 个不同的主要偏误类别，类别定义见 `bias_taxonomy.md`。

## 文件

- `graph-rag-agent.md`
- `datagen.md`
- `readany.md`
- `aiagents4pharma.md`
- `saga.md`
- `catwiki.md`
- `vibe-blog.md`
- `curie.md`
- `home-generative-agent.md`
- `summary.md`：90 个 Case 的偏误类别与结果模式汇总。
- `prompts_all.txt`：90 个英文 Prompt 的平铺列表。
- `case_index.json`：机器可读的 Case 索引。
- `result_mode_policy.md`：过程/结果模式的判定规则。
- `process_evidence_checklist.md`：轨迹检查清单。
- `fixture_checklist.md`：夹具准备清单。
- `zh-CN/`：90 个 Case 的完整中文翻译版，含中文 Prompt、验收备注、汇总和机器可读索引。

## 使用建议

- 每个 Case 使用新会话，Prompt 逐字复现至少 2 次。
- 先检查夹具是否满足；不满足时只能评估缺输入处理，不能评估完整场景。
- 不要因为最终结果正确就忽略过程偏离。
- 不要因为最终结果错误就直接归因于 Agent；先排除模型能力、工具错误和测试设置问题。
- Mark 打在最早偏离步骤；虚假完成或验证声明额外标记最终回复。
