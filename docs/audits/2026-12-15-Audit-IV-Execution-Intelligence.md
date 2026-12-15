# Project Nova — Audit IV: Execution Architecture & Autonomous Intelligence

Date: 2026-12-15 (ICT). Baseline: 5.1.45-nova, protocol 2, versionCode 105; source HEAD 64bf001 (5.1.44). Scope: source and existing journal inspection, local inference and transport ping tests. No source, APK, permissions or UI actions changed. Local inference and transient CLI/session processes were executed.

## 1. Execution architecture

Existing layers: recipe_runner (fixed recipes), graph_runner (state graph routing), execution_engine (predefined goals), autonomous_runtime (finite goal batch and durable checkpoint), goal_runtime (Vietnamese exact aliases), unified_runtime 7.0 (34 typed operations), adaptive_task (conditional forward-only stages), goal_agent 7.1-rc1 (milestone strategy selection), NativeJobEngine (four native action kinds with postcondition verification). These are existing overlapping generations, not nine proposed new modules.

goal_runtime has 14 exact aliases; autonomous_runtime has 11 named goals; combined goal_runtime has 14 named goals. goal_agent accepts four kinds: tab, local_search_trial, find_label, inspect. It chooses prewritten strategies, e.g. already_satisfied vs navigate based on observation. No general local natural-language planning or open-ended autonomous tool selection established.

Live parser calls (no actions): "mở ảnh rồi mở bộ sưu tập" -> gallery.photos, gallery.collections. "mở thư viện ảnh" and "mở ứng dụng máy tính" -> Unsupported or ambiguous goal; no execution. Exact alias parsing is not general NLU.

## 2. Existing journals (not newly executed or independent production success rates)

| Directory | DONE | BLOCKED | Total |
|---|---:|---:|---:|
| unified-runs | 76 | 6 | 82 |
| adaptive-runs | 6 | 1 | 7 |
| agent-runs | 3 | 0 | 3 |

92 records, possibly nested and including prior tests; provenance of all records not classified. Goal agent receipts: 11 tab, 4 local_search_trial, 2 find_label, 1 inspect (18). All six blocked unified records report OUTCOME_REVIEW_REQUIRED; five blocked before first verified step, one at step 1 of 7. Adaptive outcomes: 2 DONE/COMPLETED_PATH/goal_verified true; 2 DONE/COMPLETED_PATH/goal_verified absent; 2 DONE/OBSERVATION_ONLY/goal_verified absent; 1 BLOCKED/GOAL_NOT_MET/false. DONE is not synonymous with verified goal. Existing autonomous checkpoint DONE next=11; exploration checkpoint DONE next=4; goal-plan checkpoint DONE. No claims of a newly executed full workflow.

## 3. Transport overhead: reproduced

Five sequential pings through ui_agent.invoke (fresh Node CLI) and universal_runtime.Session (persistent ui_session.cjs). CLI samples ms: 465,299,286,289,286; median 289; total 1625. Session samples ms: 4,3,3,2,3; median 3; total including setup/teardown 315. Both 5/5 PASS. Warm median ratio ~96.3x, full five-request ratio ~5.16x. This is one local ping trial, not application automation latency, remote ChatGPT latency, or an exhaustive performance benchmark. Existing persistent session can amortize startup; assess remaining one-shot consumers before creating new transport.

## 4. Local AI: runtime success is not semantic success

Actual local_ai.generate with installed SmolLM2-135M-Instruct-Q4_K_M.gguf, llama.cpp CPU, default four threads:
- Prompt: Answer with a single number: What is 2 + 3? (16 tokens): PASS, output "[end of text]", 681 ms.
- Prompt: What is the capital of France? Answer in one word. (24 tokens): PASS, output "[end of text]", 589 ms.
- Prompt: Complete this sentence: The sky is usually (24 tokens): PASS, output 'a bit darker in the morning.\n\nI changed "usually" to "usually" because "usually" is a', 732 ms.

Model execution works, but two simple questions were unanswered despite wrapper PASS. Third output is nonempty but not evidence of planning intelligence. Wrapper checks process exit and nonempty stdout; it does not check meaningful answer. Prompt formatting, stop token handling and model capability require separation in follow-up. No conclusion about general model accuracy from three probes. Local model remains advisory-only in current implementation.

## 5. Recovery and outcome semantics

NativeJobEngine uses AtomicFile, plan digest, durable phases PREPARED/DISPATCHING/AWAITING_POST/VERIFIED, observation postconditions and per-step receipts. Same job ID+same plan returns status rather than replays; process restart classifies unfinished work INTERRUPTED or OUTCOME_UNCERTAIN, and fully verified work DONE. It is journal recovery, not automatic continuation of arbitrary jobs. Native job actions: open/click/set_text/assert. Native engine full interruption recovery not re-tested here; five Kotlin test files found (InstallEvidence, RequestDeadline, ExecutionOutcome, JournalRecovery, BridgeStreams), tests not rerun.

Unified runtime and goal agent retain intermediate outputs ephemerally; blocked/in-flight generally reject resume. Goal agent can resume at verified milestone boundaries but child failures block the enclosing milestone. Adaptive_task accepts only forward edges, four fixed predicate operations, no resume for nonfresh graph. A terminal without require can mark DONE with goal_verified false. Historical journals can omit this field. Need distinguish process success, dispatch acknowledgement, verified milestone and actual user goal. Avoid treating all incomplete states as identical or adding approval layers; preserve accurate outcome and side-effect handling.

## 6. Consolidation implications (analysis, not product decisions)

Execution capacity already exists at several levels. Local intelligence is not yet established as a general planner. Existing typed plans, state graphs, goal strategies and native jobs need responsibility/contract reconciliation rather than indiscriminate rewriting. Compare actual consumer use, shared primitives, recovery behavior and outcome semantics. Prioritize the existing persistent transport where appropriate. Do not equate more engines or test counts with greater autonomy.

## Evidence and limitations

Files: ~/AI-Workspace/Runtime/POCO-Agent/{goal_runtime,autonomous_runtime,goal_agent,adaptive_task,unified_runtime,agent_gateway,execution_engine,universal_runtime,local_ai,graph_runner,recipe_runner}.py; ui_session.cjs; agent-runs, adaptive-runs, unified-runs; active native source service/NativeJobEngine.kt, ExecutionOutcome.kt and test/kotlin/JournalRecoveryTest.kt. RDC live outputs dated 2026-12-15. No production job was run, no new implementation or constraints introduced. Full-system audit remains partial; remaining E2E recovery, execution-path coverage, provenance/release and product experience audits.
