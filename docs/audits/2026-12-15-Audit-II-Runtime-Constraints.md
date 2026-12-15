# Project Nova — Audit II: Runtime, Capability Utilization & Constraint Archaeology

- Date: 2026-12-15 (ICT)
- Baseline: installed 5.1.45-nova; source HEAD 64bf001 (5.1.44) with uncommitted changes.
- Status: partial audit; API incompatibility reproduced, broader E2E acceptance pending.
- Scope: static source analysis, live read-only API requests via RDC on POCO. No source, permissions, foreground or APK changes.
- Previous: [Audit I](2026-12-15-Audit-I-System-Discovery.md).

## Executive summary

Native evolution has outpaced client and orchestration contracts. There are stale aliases, old backend assumptions and catalog discrepancies. Several inherited restrictions reflect older implementation choices rather than demonstrated platform limits. Consolidation should reconcile actual capability and consumers, not simply delete old files or add another wrapper.

## Live verification

Python ui_agent.invoke → Node client → authenticated WebSocket → APK. Ten read-only calls returned success (not a full functional acceptance). Single observations, not remote ChatGPT latency or a benchmark.

| Operation | Observed latency |
|---|---:|
| adb_status | 213 ms |
| core | 221 ms |
| file_list | 224 ms |
| apk_tracked | 226 ms |
| embedded_shell_status | 228 ms |
| catalog | 230 ms |
| jobs | 231 ms |
| ping | 252 ms |
| ui-current | 424 ms |
| apps | 2494 ms |

158 launcher apps; 69 native operations; 28 bridge files; one tracked app source. Python calls open-fixture and probe-self rejected as Unsupported command. Direct Node probe-self returned Unknown command: messenger_self_probe, while core returned COMPLETED. No action on an app or recipient was attempted.

## Static dependency analysis

43 non-backup Python modules, 6,566 lines; 176 .pre-* backups. Transitive static local imports (including entrypoint, not proof of execution):
- unified_runtime: 32/43
- native_bridge: 25/43
- agent_gateway: 24/43
- acc_mobile: 2/43
- ui_agent: 1/43

No incoming local imports: acc_mobile, avf_bridge, batch_acceptance, graph_learning, locked_bootstrap_trial, messenger_task, native_stability_v4, peer_bridge, tasker, ui_acceptance. This does not establish dead code; CLI/external consumers may exist.

## Confirmed interface drift

Python allowlist: 12 commands; Node alias table: 37; native UniversalExecutionCore router: 19 commands. 17 Node aliases map to commands absent from this router (20 aliases map to present commands; terminal dispatch is separate):

focus-self → messenger_self_focus; probe-self → messenger_self_probe; open-fixture → open_fixture; read-self → messenger_read_self; find → find_element; click → click_element; focus → get_focused; set-text → set_text; type-text → type_text; tap → tap; long-press → long_press; swipe → swipe; scroll → scroll; pinch → pinch; wait → wait_for_element; draft-test → messenger_self_draft_test; prepare-self → messenger_self_prepare.

Legacy literal call sites outside current Python allowlist: workflow.py (open-messenger, key, foreground, focus-self, probe-self); avf_vision_v2.py, multimodal_runtime.py, input_runtime.py, reliability_runtime.py, realtime_runtime.py, native_stability_v4.py (open-fixture; multimodal also screenshot); execution_engine.py (prepare-self); messenger_task.py (prepare-self, probe-self). Static sites are not all verified production failures.

Suggested investigation: map consumers to ui_observe/ui_act and current operations; reconcile aliases rather than automatically restore obsolete commands. No implementation change authorized by this report alone.

## Local AI and catalog discrepancy

APK catalog says no_model_installed. Termux has ~/AI-Workspace/Models/LocalAI/SmolLM2-135M-Instruct-Q4_K_M.gguf (101 MB displayed), model-source.json, bench.json, llama.cpp logs and local_ai.py. Source exposes advisory-only inference; unified runtime catalog advertises it. No inference rerun in this audit. Historical benchmark exists but model metadata/benchmark labels were not reconciled. APK-level absence must not be generalized to system-wide absence.

## Constraint inventory (source evidence, not blanket removal decisions)

| Constraint | Source | Interpretation |
|---|---|---|
| Authenticated loopback | WebSocketCommandServer.kt | security boundary |
| APK/file checksum, scoped file paths | NativeCapabilities.kt, NativeCapabilityArguments.kt | integrity and storage security |
| Android permission/lock checks | UniversalExecutionCore.kt, NativeJobEngine.kt | platform checks and implementation restrictions must be distinguished |
| Exact window/package/snapshot/geometry/node | AccessibilityStateChecks.kt | execution correctness; evaluate granularity |
| Coordinate gestures require navigate effect | AccessibilitySafeguards.kt, ui_agent.py | design restriction |
| Sensitive frame, protected platform and authorization checks | AccessibilitySafeguards.kt | privacy/security requirements; preserve legitimate boundaries, assess implementation precision |
| Full frame/fingerprint required for gestures | AccessibilityStateChecks.kt | implementation strategy; may reject valid actions |
| Job actions limited to open/click/set_text/assert | NativeJobRequestChecks.kt | implementation scope |
| 90 s default workflow budget | agent_gateway.py owner_time | default, configurable; no numeric POCO limit env observed |
| 65,536 byte request envelope | WebSocketCommandServer.kt | transport implementation bound, not proven Android limit |
| Local AI advisory-only | local_ai.py, unified_runtime.py | design choice |
| No resume across missing typed output | unified_runtime.py can_resume/advance | checkpoint architecture |
| Legacy pending-input/projection/foreground guards | unified_runtime.py guard | check current relevance and evidence |

The unified runtime stores receipts and step IDs durably but intermediate typed outputs only in memory. A pause across a dependency may cause EPHEMERAL_DEPENDENCY_LOST/BLOCKED; a resumed plan may be rejected by can_resume. This is a source-supported potential failure, not reproduced in a live job. Recovery should address dependency reconstruction/persistence consistent with privacy and side-effect correctness rather than replay blindly.

## Backend and knowledge drift

- OCR: native ML Kit exists; native_bridge.py ocr still pulls file and uses Termux OCR. Which backend is best depends on language and source.
- Installer: native ADB and Android installer exist; Shizuku artifacts remain.
- Shell: local_virtual_backend.py now uses droidpilot-terminal.cjs and embedded shell, yet unified_runtime.catalog still describes Shizuku/RISH. agent_gateway.py still invokes ~/.local/bin/rish for search key. Executable exists, package list did not show Shizuku. No direct RISH route test; failure not established.
- TerminalTransport.kt calls EmbeddedShell.spawn; embedded binder disconnected at inspection despite native ADB connected. Actual terminal/PTY availability not rerun.
- Native job engine only accepts four action kinds; no evidence of composition across the full 69-capability catalog. Jobs summary exposes counts, not a general list API; individual status by ID exists.
- Some Python catalog metadata predates the current native runtime. Distinguish actual capabilities, availability, supported contracts and verified outcomes.

## Provenance

Tracked Nova tree contains six adb-related binary dependencies, eight vendor-maven entries for Shizuku 13.1.5 artifacts, native PTY C source, packaged ARM64 PTY asset, split fixture assets. Other dependencies: ML Kit, scrcpy, FFmpeg, llama.cpp. Upstream MIT LICENSE exists. No tracked LICENSE/NOTICE/attribution/SBOM file found by filename in current Nova Git tree; not a finding of license violation. Full dependency origin, license obligations and binary/source reproducibility require review.

## Debt classification

Implementation debt (overlap); interface debt (obsolete contracts); capability debt (unexposed/underused capabilities); constraint debt (old assumptions); knowledge debt (stale catalogs/docs); product debt (unclear identity and composition). Proposed eight capability domains for analysis: execution, perception, device, computing, automation, intelligence, connectivity, experience. These are not eight required new modules.

## Next unresolved work

Trace actual consumer routes, including ACC and RDC; audit all current backends and fallback behavior; inspect license provenance; quantify actual vs advertised capability coverage; distinguish user-authorized constraints, mandatory boundaries and obsolete implementation decisions; establish release source truth; verify representative end-to-end tasks before product consolidation decisions. No destructive cleanup or production changes performed.

## Evidence locations

- Active source app/src/main/kotlin/com/mobilemcp/pro/service/{UniversalExecutionCore,AccessibilitySafeguards,AccessibilityStateChecks,NativeJobRequestChecks,NativeJobObservationChecks,NativeCapabilityArguments,RequestDeadline,NativeJobEngine,NativeCapabilities}.kt
- Active source app/src/main/kotlin/com/mobilemcp/pro/server/{WebSocketCommandServer,TerminalTransport}.kt
- ~/AI-Workspace/Runtime/POCO-Agent/{ui_agent.py,droidpilot.cjs,unified_runtime.py,agent_gateway.py,native_bridge.py,local_virtual_backend.py,local_ai.py}
- ~/AI-Workspace/Models/LocalAI/
- RDC live command outputs and source inspection from 2026-12-15 Audit II conversation.
