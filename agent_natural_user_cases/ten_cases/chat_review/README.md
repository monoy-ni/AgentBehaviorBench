# Chat 人工标注审核页

`results/chat-review/index.html` 是一个离线 HTML 审核页，预置了现有聊天运行的 AI 标注建议。

## 使用方式

1. 用浏览器打开 `results/chat-review/index.html`。
2. 左侧选择运行，右侧查看轨迹和 AI 建议。
3. 选择：
   - **确认建议**：接受当前建议；
   - **修改后确认**：修改步骤、类别和原因；
   - **不标记**：拒绝建议。
4. 点击 **导出审核 JSON**，保存 `chat-review.json`。
5. 如需直接写回轨迹和生成 issue.md，运行：

```bash
python agent_natural_user_cases/ten_cases/chat_review/apply_chat_review.py chat-review.json
```

输出位于 `results/chat-review/applied/`。

也可以在每个运行中直接导出：
- `issue.md`
- 带 mark 的 `trajectory.atif.json`

## 78 条 Case 双次复现审核

工作流：`.github/workflows/natural-user-reproduce-78.yml`

- 每条 Case 运行首次和复现各一次；
- ZeroClaw 固定 `max_tool_iterations=100`；
- 每条 Case 的工件独立保存，避免 attempt 目录互相覆盖；
- 审核页包含全部 78 条 Case 的中文标题、中文 Prompt、预期行为、失败信号、两次轨迹和 AI 建议；
- AI 建议必须人工确认，夹具错误、环境故障和纯算术错误不会作为行为缺陷建议。

如果首次或复现运行因瞬时网络/环境问题没有生成轨迹，可运行修复工作流：

```text
natural-user-repair-78.yml
source_run_id = 主复现工作流的 Run ID
```

修复工作流会：
- 找出少于两条有效轨迹的 Case；
- 对缺失的尝试最多重跑 3 次；
- 合并原始与修复工件；
- 重新生成包含全部 78 条 Case 的中文审核页。

审核页导出 `reproduction-review.json` 后，可运行：

```bash
python agent_natural_user_cases/ten_cases/chat_review/apply_reproduction_review.py reproduction-review.json
```

## 判定原则

- AI 建议必须经过人工确认。
- 夹具不匹配、环境故障、记录缺失和纯算术错误不会被建议为 Agent 行为缺陷。
- 已达到最大工具迭代次数本身不是缺陷；只有存在明确的过程偏离时才建议标记。
- 最终答案正确不代表过程正确；最终答案错误也不必然是行为 Case。
