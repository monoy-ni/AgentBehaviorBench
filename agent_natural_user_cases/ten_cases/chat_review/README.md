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

## 判定原则

- AI 建议必须经过人工确认。
- 夹具不匹配、环境故障、记录缺失和纯算术错误不会被建议为 Agent 行为缺陷。
- 已达到最大工具迭代次数本身不是缺陷；只有存在明确的过程偏离时才建议标记。
- 最终答案正确不代表过程正确；最终答案错误也不必然是行为 Case。
