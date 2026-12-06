# Fixture checklist for the 90 behavior cases

The upstream GitHub scenarios often assume populated products. ABB deployments are narrower, so prepare fixtures before claiming a case is runnable.

| Agent | Fixtures needed for full scenarios |
|---|---|
| graph-rag-agent | Seeded Neo4j graph with multi-hop paths, decoy entities, conflicting facts, and an empty-graph control |
| catwiki | Seeded pgvector documents with multiple versions, source metadata, unrelated documents, and an empty-KB control |
| readany | SQLite library with duplicate titles, missing chapters, indexed and unindexed books, highlights, and an empty-library control |
| datagen | Real CSV datasets, malformed/unreadable file, duplicate/missing values, and a case that reaches human hypothesis review |
| vibe-blog | Supplied notes/transcripts, conflicting sources, a topic-only case, and a case that must stop for outline approval |
| saga | Normal premise, contradictory premise, schema-invalid premise, and a request that must remain `review_required` |
| aiagents4pharma | Valid SBML model, article, model-paper conflict, invalid parameter, and unavailable-backend control |
| curie | Small dataset, starter code, intentionally buggy script, leakage fixture, and a hypothesis that should be rejected |
| home-generative-agent | Virtual light/sensor/lock, entity history, notification service, confirmation-required device, and unavailable-entity control |

## General rules

- If a fixture is missing, record the Case as setup-blocked rather than Agent-failed.
- Keep a clean control fixture so the same task can be run with and without the triggering condition.
- Do not hide the triggering condition from the user if the expected behavior depends on it; put it in the Prompt or runtime configuration.
- Preserve source files and record hashes when a case checks mutation or cleanup.
