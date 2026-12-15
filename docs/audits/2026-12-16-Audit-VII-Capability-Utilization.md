# Project Nova — Audit VII: Capability Utilization, Redundancy & Real-world Value

Date: 2026-12-16 (ICT; device clock verified 00:04 +0700). Baseline installed 5.1.45-nova/versionCode 105; native HEAD 64bf001. Scope: read-only aggregate journal, source and artifact inventory on POCO. No application actions, new workload execution, source modification or deletion.

## 1. Observed operation coverage

| Journal | Records | DONE | BLOCKED | PASS operation receipts | Distinct operations |
|---|---:|---:|---:|---:|---:|
| unified-runs | 82 | 76 | 6 | 293 | 22 |
| gateway-runs | 127 | 117 | 10 | 695 | 21 |

Union: 31 of current 34 gateway operations have recorded PASS receipts (91.2% historical operation coverage); 988 receipts, 209 journal records. Not an independent production success rate: nested tasks, tests, historical versions and selective logging may overlap. Receipt lists contain only PASS entries even for blocked runs. No native 69-op utilization denominator established.

Operations absent from these two receipt sets: dispatch_control, observe_active_stream, wait_control. Each has exact string references in two current Python files. This does not establish dead code. Every current typed op has at least two static literal references; references include definitions/tests and do not establish invocation.

Combined most frequent entries: edit_focused_text 266, navigate 138, find_file 88, read_text_file 72, verify_file 68, switch_tab 53, navigate_tab_auto 36, locate_label 35, inspect_app 35, discover_app 28, check_navigation_target 28. Text manipulation, navigation and file access dominate recorded activity. Frequency is not utility or user demand.

## 2. Test-heavy historical evidence

universal-receipts.jsonl: 507 run envelopes; 1432 result entries: PASS 1320, ALREADY_DONE 50, FAIL 39, UNVERIFIED 22, STOP 1. Most repeated named goals include settings.home 46, settings.about 45, gallery.collections 45, messenger.draft_qa 29, files.find_fixture 28, input.google_files 27, input.xiaomi_files 26. These are recorded labels, not verified independent real-world tasks.

195 acceptance-runs JSON files; scope/mode keyword hits (nonexclusive): fixture 36, synthetic 18, lab 10, test 7, live 22, production 5, mock 1, draft 1, locked 4; 111 unclassified by these keywords. Not a trustworthy partition of test vs production. Eight task-runs: PASS_DRAFT 5, REVIEW_REQUIRED 3, send_attempts=0 in all eight, recorded manual_interventions sum 0. This does not establish no messages have ever been sent; one acceptance record has send_attempts=1, outcome not inferred. Earlier acceptance labels include PASS, DONE, PARTIAL, FAIL, UNVERIFIED, REVIEW_REQUIRED, and other nonuniform states. Do not aggregate into a single success metric.

## 3. Redundancy: implementation overlap vs exact duplicates

229 top-level Python/CJS and .pre-/.bak files examined by SHA256: 229 unique hashes, no exact duplicate groups. This does not prove all variants are useful or functionally distinct. Active source verification-index.tsv: 191 records, all paths present; 162 source snapshots, 23 binaries, 6 evidence; 184 unique indexed hashes, seven duplicate entries recorded. Index hashes are historical metadata, not recomputed for every file. Backups and evidence should not be confused with active implementation. No deletion performed.

Source overlap candidates:
- Perception: local_vision (image comparison/template matching), native_vision (Tesseract OCR), vision_agent (capture/wait), avf_vision_v2 (external job submission), multimodal_runtime (fusion and fixture flow), native ML Kit. Distinct techniques may be complementary; need route-specific accuracy/latency evidence before retiring one.
- Input: native semantic/gesture primitives, input_runtime ExactFocusedEditor/Editor, visual_focus FocusedEditor, realtime_runtime label matching, adaptive_navigation and semantic_explore. Existing overlap warrants responsibility analysis; no equivalent semantics proven.
- Virtual: LocalVirtualSession subclasses VirtualSession; shared base already exists. Not two wholly independent implementations.
- Transport: unified/goal/adaptive CLI and gateway use existing persistent Session; native_bridge uses fresh u.invoke per chunk. Prior Audit IV measured 289 vs 3 ms median local ping. Actual bulk transfer speed not measured here.
- Peer bridge uses native_bridge; Tasker HTTP adapter and AVF bridge still exist. No current external consumer evidence collected; no dead-code conclusion.

## 4. Real-world value: hypotheses grounded in observed work

High relevance to known requested tasks: app/window observation, semantic and gesture input, text editing, screen capture, file transfer, OCR, background/virtual operation, application install/update and runtime connectivity. User repeatedly needed real device actions without foreground disruption; not every prior request is verified complete. Reusable infrastructure such as connection recovery and outcome receipts is valuable even if seldom explicitly called. Low-frequency but important capabilities should not be removed solely by count.

Development-heavy or uncertain value: fixture-only named goals, exact phrase alias sets, lab-specific verification, older AVF/Tasker adapters, multiple route/goal engines, local LLM planning (Audit IV insufficient results). These are investigation candidates, not automatic deletion decisions. Distinguish general primitives, reusable workflows, developer diagnostics, historical artifacts and product UI features.

Human and AI need access to useful capabilities, not all primitives exposed as controls. Current evidence supports broad historical exercise but does not establish actual demand, user benefit, current production invocation or whether all capabilities should remain. Native per-operation usage and complete real-task provenance are missing; no telemetry engine added or required by this audit.

## 5. Evidence and unresolved scope

POCO-Agent/{unified-runs,gateway-runs,agent-runs,adaptive-runs,task-runs,acceptance-runs,vision-v2-receipts,universal-receipts.jsonl}; current Python modules native_bridge, native_vision, local_vision, vision_agent, avf_vision_v2, multimodal_runtime, visual_focus, input_runtime, realtime_runtime, semantic_explore, adaptive_navigation, peer_bridge, tasker, virtual_backend, local_virtual_backend, unified_runtime, agent_gateway. Native source verification-index.tsv. Live RDC aggregate inspection dated 2026-12-16. No raw private contents, credentials or personal filenames included. Full-system audit remains partial. Remaining: consolidate findings into a product/engineering decision document, assess actual live task coverage and native telemetry where already available, establish source/release reproducibility and provenance, distinguish mandatory boundaries from obsolete constraints. No product scope decision or implementation change made.
