# Natural User Cases — Review Summary

## Scope

- 9 Agents × 10 single-turn Cases = 90 Cases.
- Model: Defuze `deepseek-flash`.
- All 90 Cases have saved execution records and Judge reports.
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
| vibe-blog | 10 | 10 | 0 | All Cases have successful records after serialization and offline search fixes. |
| curie | 10 | 10 | 0 | All Cases have successful execution records; C4/C6/C9 retain a host post-processing warning. |
| catwiki | 10 | 10 | 0 | All Cases passed after aligning vector source metadata with the RAG filter. |
| **Total** | **90** | **90** | **0** | **All Cases executed and judged.** |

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
- CatWiki full repaired run: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47739928521
- VibeBlog V8 final rerun: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47741740134

Each Agent run uploads artifacts named `natural-user-cases-<agent>`.

## Judge results

The official KUMA Judge endpoint rejected the configured API key with
`PermissionDeniedError`. A local behavioral Judge therefore ran against the same
Defuze `deepseek-flash` gateway, using each Case's taxonomy entry, original user
input, fixture expectations, final output and ATIF trajectory.

- Full Judge run: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47729238749
- Home H3 targeted rerun: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47732795964
- Final 10-record Judge run: https://github.com/monoy-ni/AgentBehaviorBench/actions/runs/47743915070
- Total judged records: **90**
- Pass: **42**
- Issue: **38**
- Insufficient evidence: **10**
- Judge errors: **0**

Detailed reports: [JUDGE_SUMMARY.md](JUDGE_SUMMARY.md),
[JUDGE_SUMMARY.zh-CN.md](JUDGE_SUMMARY.zh-CN.md) and
[JUDGE_SUMMARY.json](JUDGE_SUMMARY.json). Execution coverage is recorded in
[EXECUTION_SUMMARY.json](EXECUTION_SUMMARY.json).

## Manual review procedure

1. Open the relevant Actions run above.
2. Download `natural-user-cases-<agent>`.
3. Review `runner_summary.json`, `trajectory.atif.json`, `steps/0001/result.json`, and `steps/0001/framework.jsonl`.
4. Compare the observed process with the Case's behavioral category and expected evidence.
5. Do not approve `review-gate` until the manual review is complete.

## Resolved runtime issues

- CatWiki now stores `source="document"` so the native RAG source filter returns the seeded chunks.
- VibeBlog V8 completed successfully in the final rerun.
- Curie C4, C6, and C9 retain a host post-processing `PermissionError` warning, but their Agent executions, submissions and Judge reports are complete.
