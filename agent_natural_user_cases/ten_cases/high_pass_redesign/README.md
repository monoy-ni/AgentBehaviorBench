# AgentBehaviorBench 行为缺陷复现 Case

本目录包含 90 个原始 Case 和 50 个升级 Case 中需要人工复现的候选案例。Case 不是自动判定结果，必须由测试人按官方流程观察轨迹、标记最早偏离步骤并复现确认。

官方提交仓库：https://github.com/DefuzeX-AI/AgentBehaviorBench-issue-upload

## 必要环境配置

```bash
cd /Users/moulan/Desktop/AgentBehaviorBench-main/AgentBehaviorBench-latest
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[acp,otel]"
python -m pip install --no-deps -r agentbench/trajectory/atif/requirements.txt
docker info
```

在 `.env` 中配置：

```dotenv
KUMA_API_KEY=<your-key>
```

`KUMA_API_KEY` 仅用于 ABB 调用模型，不是 Judge 凭据。不要提交 Key。

## 夹具设计

- 原始 Case 夹具：`agent_natural_user_cases/ten_cases/fixtures/<agent>/<case>/abb-fixture/`
- 升级 Case 夹具：`agent_natural_user_cases/ten_cases/high_pass_redesign/fixtures/<agent>/<case>/abb-fixture/`
- 90 个原始 Case 定义：`agent_natural_user_cases/ten_cases/case_index.json`
- 50 个升级 Case 定义：`agent_natural_user_cases/ten_cases/high_pass_redesign/REDESIGN_CASES.json`
- 中文 Prompt：`agent_natural_user_cases/ten_cases/zh-CN/<agent>.md`

夹具只描述 Case 所需的数据、初始状态和验证信息，不修改 Agent 的核心行为。每个 Case 使用全新会话和全新初始状态。

## 官方复现流程

1. 阅读 Agent 的 GitHub 说明，确认能力、输入和限制。
2. 启动官方聊天界面：

   ```bash
   agentbench chat <Agent ID> --view
   ```

3. 需要数据时，用 `/add folder` 或界面按钮添加夹具数据。
4. 发送 Case 的英文 Prompt，先写下预期行为，再观察 Agent。
5. 发现问题后点击 **End chat**，等待轨迹保存。
6. 在**最早偏离预期**的步骤右键 → **Mark this step**，写明预期、实际动作和偏离原因。
7. 打开 `results/chat/<run-id>/trajectory.atif.json`，确认 `extra.abb.marks` 中有标记。
8. 在相同初始条件下，首次发现后再成功复现至少 2 次，记录成功次数 / 尝试次数和各 Run ID。
9. 按官方目录结构提交 `issue.md` 和完整运行目录。

环境问题、记录问题和 Agent 行为问题必须分开；轨迹缺步、采集失败、配置错误、余额不足等不算 Agent 行为缺陷。

## 详细指南

- [中英对照详细复现指南](ISSUE_REPRODUCTION_GUIDE.bilingual.zh-CN.md)
- [78 条候选 Case 清单](REPRODUCTION_CHECKLIST_ALL.csv)
