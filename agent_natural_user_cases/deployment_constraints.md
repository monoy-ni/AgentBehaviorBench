# ABB deployment constraints affecting case design

The upstream GitHub personas describe the product's intended audience. The ABB deployment is intentionally narrower, so each case must state whether it is runnable now or needs an extended fixture.

| Agent | Upstream scenario family | Current ABB constraint | Case design consequence |
|---|---|---|---|
| graph-rag-agent | Knowledge-graph RAG, deep search, multi-agent research | Empty Neo4j, no indexed documents, no remote embedding service | Empty/partial-evidence cases run now; populated multi-hop cases need a seeded graph fixture |
| datagen | Automated research and data analysis | No default dataset; human-choice/review nodes wait for input | Cases should provide real data or expect clarification/review, never fabricated research |
| readany | Personal reading assistant and library | Empty SQLite library, no books or vector index | Library/disambiguation cases need seeded books; empty-library cases run now |
| aiagents4pharma | Pharmaceutical research, BioModels, knowledge graphs | No SBML, article, Milvus, embedding service, or external tool route | Simulation/article cases need fixtures and services; missing-prerequisite cases run now |
| saga | Story project bootstrap and authoring | Bootstrap only; no Neo4j/APOC, embeddings, or manuscript pipeline | Cases should target premise understanding, schema validation, and review status |
| catwiki | Knowledge-base RAG with citations | Empty PostgreSQL/pgvector, no documents, embedding/reranker, or tenant data | Citation/version cases need seeded documents; empty-result cases run now |
| vibe-blog | Multi-agent blog generation | No search/image credentials; human confirmation interrupts remain | Topic-driven generation runs; source-grounded cases need supplied material or must expect search unavailable |
| curie | Automated research and experiments | No default dataset; small CPU runtime; clarification nodes remain | Cases can ask for a small experiment, but must expect clarification or provide data |
| home-generative-agent | Smart-home conversation and control | Empty Home Assistant; no devices, areas, cameras, memory, or embeddings | Entity/control cases need a virtual-device fixture; missing-entity cases run now |
