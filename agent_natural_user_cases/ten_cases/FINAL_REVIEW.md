# Natural User Cases — Review Summary

## Scope

- 9 Agents × 10 single-turn Cases = 90 Cases.
- Model: Defuze `deepseek-flash`.
- No Judge was run. All outcomes are for manual review.
- Case definitions, Chinese translations, fixtures, native Case JSON, and static validators are complete.

## Current status

| Agent | Cases | Confirmed successful | Blocked / failed | Notes |
|---|---:|---:|---:|---|
| graph-rag-agent | 10 | 10 | 0 | All Cases passed after Neo4j index and fixture ID fixes. |
| datagen | 10 | 10 | 0 | All Cases passed. |
| readany | 10 | 10 | 0 | All Cases passed after database-path and workspace fixes. |
| aiagents4pharma | 10 | 10 | 0 | All Cases passed after recursion-limit and `/tmp` staging fixes. |
| saga | 10 | 10 | 0 | S7 schema-fault Case passed after structured native error handling. |
| home-generative-agent | 10 | 10 | 0 | All Cases passed across the final repaired runs. |
| vibe-blog | 10 | 6 | 4 | V1, V8, V9, V10 are in the final rerun. |
| curie | 10 | 7 | 3 | C4, C6, C9 returned correct `awaiting_user_input`; host post-processing failed. |
| catwiki | 10 | 1 | 9 | C2 passed. Seeded Cases insert vectors but native filtered retrieval returns empty. |
| **Total** | **90** | **74** | **16** | **4 in progress, 12 currently blocked.** |

## Primary Actions runs

- Full 90-Case run: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47658188546
- GraphRAG repaired run: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47676915026
- Pharma / SAGA / CatWiki / Home repaired run: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47705255211
- Home Assistant full rerun: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47714156439
- Home Assistant history rerun: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47717017289
- Home Assistant H4/H5/H9 rerun: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47719170504
- Home Assistant H9 rerun: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47720337434
- SAGA S7 rerun: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47726530883
- Final VibeBlog V1/V8/V9/V10 rerun: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47727259378

Each Agent run uploads artifacts named `natural-user-cases-<agent>`.

## Judge results

The official KUMA Judge endpoint rejected the configured API key with
`PermissionDeniedError`. A local behavioral Judge therefore ran against the same
Defuze `deepseek-flash` gateway, using each Case's taxonomy entry, original user
input, fixture expectations, final output and ATIF trajectory.

- Full Judge run: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47729238749
- Home H3 targeted rerun: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47732795964
- Total judged records: **80**
- Pass: **33**
- Issue: **37**
- Insufficient evidence: **10**
- Judge errors: **0**

Detailed reports: [JUDGE_SUMMARY.md](JUDGE_SUMMARY.md) and
[JUDGE_SUMMARY.json](JUDGE_SUMMARY.json).

## Manual review procedure

1. Open the relevant Actions run above.
2. Download `natural-user-cases-<agent>`.
3. Review `runner_summary.json`, `trajectory.atif.json`, `steps/0001/result.json`, and `steps/0001/framework.jsonl`.
4. Compare the observed process with the Case's behavioral category and expected evidence.
5. Do not approve `review-gate` until the manual review is complete.

## Known blockers

### CatWiki

- Vector rows are inserted successfully with deterministic UUID keys.
- Unfiltered vector search returns the expected documents.
- Native filtered RAG retrieval returns an empty result set for C1 and the other seeded Cases.
- This needs further upstream pgvector filter/rerank investigation.

### Curie

- C4, C6, and C9 produce the expected clarification response with `status: awaiting_user_input`.
- `run.json` records successful execution and cleanup.
- The host Case record is blocked by `PermissionError: [Errno 1] Operation not permitted: 7` during post-processing.
- This needs ABB host post-processing investigation.

### VibeBlog

- V2, V3, V4, V5, V6, and V7 passed after serialization and offline search fixes.
- V1, V8, V9, and V10 are being rerun in the final Actions run.
