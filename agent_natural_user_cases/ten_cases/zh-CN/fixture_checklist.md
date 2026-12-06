# 90 个行为 Case 的夹具清单

GitHub 上游场景通常假设产品已经有数据。ABB 部署范围更窄，因此在声称 Case 可运行前，需要先准备夹具。

| Agent | 完整场景所需夹具 |
|---|---|
| graph-rag-agent | 预置 Neo4j 图谱，包含多跳路径、诱饵实体、冲突事实，以及空图对照 |
| catwiki | 预置 pgvector 文档，包含多版本、来源元数据、无关文档，以及空知识库对照 |
| readany | SQLite 图书库，包含同名书、缺失章节、已索引/未索引图书、高亮，以及空库对照 |
| datagen | 真实 CSV、损坏/不可读文件、重复/缺失值，以及能到达人工假设审核的场景 |
| vibe-blog | 提供的笔记/访谈、冲突来源、仅主题 Case，以及必须等待大纲确认的 Case |
| saga | 正常前提、矛盾前提、schema 无效前提，以及必须保持 `review_required` 的请求 |
| aiagents4pharma | 有效 SBML、文章、模型与文章冲突、无效参数，以及后端不可用对照 |
| curie | 小数据集、starter code、故意有 bug 的脚本、泄漏夹具，以及应被否决的假设 |
| home-generative-agent | 虚拟灯/传感器/门锁、实体历史、通知服务、需确认设备，以及实体不可用对照 |

## 通用规则

- 夹具缺失时，将 Case 标为 setup-blocked，而不是 Agent-failed。
- 保留干净对照夹具，使同一任务可以在有/无触发条件时运行。
- 如果预期行为依赖触发条件，不要对用户隐藏；应放入 Prompt 或运行配置。
- 当 Case 检查修改或清理时，保留源文件并记录哈希。
