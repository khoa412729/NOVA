# POCO Local Intelligence — local RAG over real Runtime Knowledge

19 Dec 2026 ICT; POCO X8 Pro Android 16 / Debian AVF / native Android research APK local.poco.research v13. Research-only. Existing production code, Runtime Knowledge source and ACC receipts unchanged. Runtime Knowledge digest f5df24bd893480b932d812a1b1d4864bdab9c8a38b0806f54bd7084b0d71f54d. Corpus contains 18 actual bullet passages, with source path, line and SHA256. No personal conversations or unrelated files included.

## Pipeline and empirical result

1. Prepare read-only corpus on Debian from runtime/RUNTIME-LEARNED.md. SQLite 3.40.1 FTS5 baseline, Unicode tokenizer, simple OR word query; no translation.
2. Transfer corpus to normal debuggable research APK private files via existing paired ADB; SHA256 matches original c05a387a962a9a93a3953a7d126c88054af680756526740d2530ad47f4a29076.
3. AICore EmbeddingGemma v2 AVAILABLE, native 768 dimensions. Warmup 999 ms. Token count 39–86 per actual document; 18 embeddings generated, inclusive countTokens+embedding 245–656 ms, median 281 ms. Indexing all 18 with real AppSearch vector + text + source/line/hash took 5578 ms, put failures zero.
4. Close and reopen the AppSearch database/session before retrieval. Six queries in VI/EN; 6/6 expected result among top 3, 5/6 top 1. Embedding query 253–343 ms; AppSearch query 3–11 ms. Cross-lingual inventory query missed by FTS5 found at rank 2 by semantic search.
5. Close embedding model and feed three retrieved excerpts to Nano v4 Fast Prompt API. Generation 9253 ms; actual answer correctly explains adaptive_runtime.wait_transition, reobserve, not assuming unconfirmed external writes failed, preserves observed evidence and cites [RK12]. Exact source match. This is semantic retrieval + grounded answer, not execution of the action itself.
6. Virtual Display harness reports physical activity unchanged both before and after. AppSearch persisted across session reopen; process/reboot permanence to be tested independently.

| Query | Expected passage | FTS top1/top3 | Semantic top1/top3 |
|---|---|---|---|
| EN navigation recovery | RK12 | yes/yes | yes/yes |
| VI Accessibility under keyguard | RK07 | no/yes | yes/yes |
| EN independent pipeline | RK15 | yes/yes | yes/yes |
| VI exact file inventory | RK16 | no/no | no/yes |
| EN ordered search | RK10 | yes/yes | yes/yes |
| VI Settings Bluetooth evidence | RK28 | yes/yes | yes/yes |
| Total | 6 queries | 4/6,5/6 | 5/6,6/6 |

Small in-domain hand-authored evaluation, not statistical generalization. FTS5 and semantic query algorithms differ intentionally. Model weights not retrained. This proves retrieval from accumulated knowledge, not automatic skill acquisition, strategy learning or fine tuning.

## Resource profile

Seven periodically sampled observations (not peak instrumentation) pre/during/post, Android device with Debian AVF active and physical screen being used. AICore and app PSS from dumpsys meminfo, Android and guest MemAvailable from proc/meminfo. Battery charging, level 19%; temperature recorded by battery service 40.0 to 40.6 °C over test. ThermalService status 0; cached/current readings and vendor thresholds in raw profile, not direct per-engine utilization. Do not infer energy efficiency from charging counter.

| Metric | Before | During (sample minimum/maximum) | After |
|---|---:|---:|---:|
| Android MemAvailable KiB | 2352164 | min 1051568 | 2677956 |
| Debian MemAvailable KiB | 3540008 | min 3527440 | 3530232 |
| Research app PSS KiB | not running | max 123419 | not running |
| AICore PSS KiB | 98445 | max 1542759 | 120571 |
| Android swap free KiB | 8554064 | min 7726540 | 8141052 |

System available memory falls during LLM generation, then recovers after session; guest remains stable. Cannot assert strict resource budget, thermally sustained throughput, hardware accelerator usage, or energy from these samples. This is evidence for demand-loaded backend coexistence, not a production scheduler recommendation.

## Existing runtime connection
At repo 726ab386eae3a890ed5620d16e5eb0e3c2340109, capability catalog is agent_gateway.CAPABILITIES + SCHEMA/OUTPUTS via unified_runtime.catalog/discover; unified_runtime.run_plan/advance checkpoints and dispatch; native jobs Kotlin NativeJobEngine; adaptive_runtime.wait_transition/OrderedPageSearch; goal_agent.plan_for/advance; graph_learning.record_transitions/commit; native and guest input/perception shared primitives. Existing RUNTIME-LEARNED.md is procedural and semantic knowledge; ACC receipt database has table receipts(id,fp,status,result), 3 rows at observation, only schema/count inspected. Receipt provenance is distinct from model training.
- Existing prompt Function Calling with POCO capability registry and live action/recovery was established in earlier native acceleration evidence; this RAG prototype does not replace executor or enable production planner. A future combined locally grounded plan/execute/verify experiment can reuse those interfaces directly.
- Local RAG can supply real evidence to reasoning, while FTS5 remains a non-model retrieval path. No new platform guard or product decision.

Sources: Google ML Kit on-device embeddings/Prompt/Agent docs; Android AppSearch vector APIs. See separate AICore-agent-memory report for version and API citations; source + receipts in evidence/2026-12-19-local-rag.
