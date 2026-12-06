# GitHub Actions 运行说明

工作流文件：`.github/workflows/natural-user-cases.yml`

## 运行方式

1. 将包含工作流和 Case 的分支推送到 GitHub。
2. 在仓库页面打开 **Actions → natural-user-cases → Run workflow**。
3. 输入 Defuze 模型 ID，默认 `deepseek-flash`。
4. 配置 Secret：`KUMA_API_KEY`。
5. 启动后，9 个 Agent 并行运行，每个 Agent 顺序执行 10 个 Case。
6. 全部结束后，下载 `natural-user-cases-review-summary` 工件进行人工复核。
7. 在 GitHub 仓库创建 Environment `natural-user-review`，并添加 required reviewer；最后的 `review-gate` job 会等待你确认后结束。

## 工件

- 每个 Agent 一个 `natural-user-cases-<agent>` 工件，包含该 Agent 所有 Case 的 ABB 结果、轨迹、日志和 `runner_summary.json`。
- 汇总工件 `natural-user-cases-review-summary` 包含：
  - `review_summary.json`
  - `review_summary.md`

## 执行策略

- 使用 `--sdk native`，不运行 Judge，避免自动判定。
- 每个 Case 单独构建临时 Agent Unit，并注入 `abb-fixture/setup.py`。
- 使用 `--case-retries 0`，避免重复付费请求。
- 某个 Case 失败不会中断同 Agent 的剩余 Case。
- 工作流不会自动批准或提交 Issue，全部结果由人工复核。

## 前置条件

- GitHub 仓库已配置 `KUMA_API_KEY` Secret。
- Defuze 网关允许当前账户使用所选模型。
- GitHub Actions runner 可以使用 Docker。
- 全部 90 个 Case 的夹具通过 `validate_fixtures.py`。

## 当前运行

- 仓库：`monoy-ni/AgentBehaviorBench`
- 分支：`natural-user-cases-action-v1`
- Run：https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47645820965

## 已处理的运行环境问题

- ReadAny 上游符号链接和 Curie 上游子模块由 Case runner 转为 bundled source。
- Home Assistant 的 `/models` 元数据转发在临时 Case Unit 中移除，以兼容 Defuze。
- `sdk-repo`、`sdk-source` 和 `otel/raw` 不上传，避免私有目录权限和敏感证据外泄。
