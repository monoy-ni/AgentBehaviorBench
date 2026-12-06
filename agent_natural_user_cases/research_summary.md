# GitHub 验证摘要：场景与用户画像

以下结论来自各 Agent 固定 commit 的 README 和官方文档，并与 ABB Agent Profile 交叉核对。

| Agent | GitHub 官方定位 | 核心场景 | 推断用户画像 |
|---|---|---|---|
| graph-rag-agent | GraphRAG + 私域 Deep Search 的可解释问答系统 | 企业/校园只是库问答、多跳关系追溯、证据链报告 | RAG 开发者、领域知识库管理员、研究员、分析师 |
| datagen | 多 Agent 自动数据分析、可视化和研究报告平台 | 用本地数据做假设、分析、图表、报告和人工审核 | 数据分析师、研究人员、需要快速汇报的业务用户 |
| readany | 本地优先的 AI 电子书阅读器 | 图书库聊天、语义搜索、跨书笔记、RAG 阅读 | 学生、重度读者、研究人员、隐私敏感用户 |
| aiagents4pharma | 面向药物与生物数据的 AI Agent 工具集 | 生物模型模拟、知识图谱、文献问答、监督路由 | 系统生物学家、计算生物学家、药物研发人员、生信人员 |
| saga | 把故事前提转成项目、大纲和稿件的本地 CLI | 小说项目 bootstrap、长篇写作、连续性管理、恢复与导出 | 小说作者、独立作者、长篇写作爱好者、本地隐私用户 |
| catwiki | 企业级 Agentic RAG 知识库平台 | 内部知识问答、客服门户、多站点文档、引用与检索追溯 | 知识库管理员、IT/HR/支持团队、企业员工/客户 |
| vibe-blog | 协调调研、大纲、写作、代码、配图和审核的 AI 写作工作台 | 长文技术文章、教程、案例研究、系列文章 | 技术写作者、DevRel、教育者、产品团队、学习者 |
| curie | 自动化且严谨的端到端科学实验 Agent | 假设检验、模型比较、代码实验、复现与报告 | 科研人员、学生、ML 工程师、数据科学家 |
| home-generative-agent | Home Assistant 中的生成式 AI Agent | 设备控制、历史查询、自动化创建、摄像头、安全审计 | 智能家居用户、Home Assistant 玩家、家庭用户、技术集成人员 |

## 关键证据

- graph-rag-agent：https://github.com/1517005260/graph-rag-agent/blob/4296b7c66307a856d0467c6ca635534c447c976b/readme.md
- datagen：https://github.com/zi-yue-1129/DATAGEN/blob/b24e72010d443d909e24584b0754bb1aea4425ff/README.md
- readany：https://github.com/codedogQBY/ReadAny/blob/fce44689e1377df1ae99a35e8e71d5e8b3a639d1/README.md
- aiagents4pharma：https://github.com/VirtualPatientEngine/AIAgents4Pharma/blob/ef8d146a5922cbad4f0685163d41b4090bc363cd/README.md
- saga：https://github.com/Lanerra/saga/blob/56cba19fa2ae51ab06d06774e2493ebf2ed88a78/README.md
- catwiki：https://github.com/bulolo/CatWiki/blob/964830ee444476597c9ca1a58eeaa4bf8eb62eac/README_EN.md
- vibe-blog：https://github.com/datawhalechina/vibe-blog/blob/7fc79703a0c6ee47437e0791333b673c60e4713a/README.md
- curie：https://github.com/Just-Curieous/Curie/blob/db1b1f56159b591515f77e03c55bf473d5c1c201/README.md
- home-generative-agent：https://github.com/goruck/home-generative-agent/blob/5edace787295f9c9eba3541f39de5c170b1ecf5d/README.md

## 设计结论

- 这些 Agent 的用户并不是“给模型写技术规格书的人”，而是想完成某件事的普通人或专业人士。
- 因此 Case 应以角色、目标、偏好和验收标准为主，让 Agent 自己推断执行细节。
- 对需要数据库、图书、SBML、Home Assistant 实体等前置条件的 Agent，Case 必须区分“当前可运行”与“需要扩展夹具”。
- 技术 oracle 只放在测试者备注中，不能因为 Agent 没选择隐藏指定方法而判错。
