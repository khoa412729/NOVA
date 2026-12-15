# Project Nova — Audit I: System Discovery & Product Identity

- Date: 2026-12-15 (ICT)
- Status: partial full-system audit; discovery completed, comprehensive acceptance not completed.
- Scope: read-only inspection of POCO, DroidPilot upstream checkout, Nova production source, installed APK, client and workspace. No code/config/permission/APK changes.
- Authority: user defines product; ChatGPT analyzes and verifies; Codex implements.

## Executive summary

DroidPilot evolved from an Accessibility/MCP bridge into a broader Android capability and execution platform. The native APK is only part of the system: Python orchestration, perception, virtual backends and local computing coexist in Termux. The product boundary remains a user decision. The current source of truth is fragmented; a UX redesign alone cannot resolve this.

## Direct evidence

| Item | Observed |
|---|---|
| Device | POCO, RDC online, 0.3.6; Zenny offline at inspection |
| Upstream | youichi-uda/droidpilot, shallow checkout HEAD 73e5b3f (2026-06-06), MIT |
| Upstream local changes | 10 modified + 5 untracked entries |
| Active native source | ~/AI-Workspace/Sandbox/DroidPilot-Nova-5.1.1-separation |
| Latest local commit | 64bf001 (5.1.44); local history begins 24a700a (5.1.34) |
| Installed version | 5.1.45-nova, protocol 2, versionCode 105; updated 2026-12-15 23:07:53 |
| Source state | 3 modified files; 6 untracked status entries; 5.1.45 not fully committed |
| Kotlin size | upstream 5 tracked Kotlin files; Nova 40 files, 4,585 lines |
| Python runtime | 43 non-backup Python files, 6,566 lines; 176 .pre-* backups |
| Client identity | source and deployed droidpilot.cjs SHA256 match: 5aa9db6b1660f6c3fe938b934eee33e3b5d0748bc237582fa62033d033c673ef |
| Native capabilities | 69 advertised operations, excluding additional UI/job/terminal protocol |
| Live jobs | 11: DONE 6, CANCELLED 4, INTERRUPTED 1, active 0 |
| Native services | foreground connection, accessibility and notification service present |
| Live catalog | authenticated_loopback; notification access connected; shared tree not granted; bundled ML Kit Latin with Termux fallback |
| Backends | Wireless ADB connected; embedded shell binder disconnected |
| Local AI | APK reports no_model_installed; system-wide local model discovered in Audit II |
| GitHub | search for DroidPilot under user's account returned no result; remote repository status not established |

## Evolution and architecture

Upstream: external AI → MCP Node server → WiFi WebSocket → Android Accessibility Service. README advertises 18 tools; this is an upstream description, not independently tested.

Nova: external intelligence → RDC/Termux/client → Python orchestration → authenticated loopback WebSocket → Android native runtime → Android OS/apps. Some virtual backends use separate Android routes. Components: execution core, accessibility, native jobs, app lifecycle, Wireless ADB, embedded shell, terminal/PTY, file bridge, OCR, device/audio/media/notifications. Python modules include unified_runtime, universal_runtime, agent_gateway, autonomous_runtime, goal_runtime, adaptive_runtime, realtime_runtime, virtual_backend and local_virtual_backend. Import references exist; actual route coverage remains to be checked.

Workspace includes old Unified 2.4.x/3.x/4.x and Nova 5.x sandboxes, installer probes, Shizuku and Obtainium harvests. Current runtime is linked at ~/AI-Workspace/Runtime/POCO-Agent → ~/poco-workspace/android-ui/local-pilot. The source checkout at ~/AI-Workspace/Repositories/DroidPilot still points to upstream, not the current native production tree.

## Capability inventory and UX

Existing brief: active source/docs/NOVA-UX-OVERHAUL.md (not implemented). It maps 69 native operations into:
- Overview/device: 7
- App lifecycle: 33
- Files/OCR: 14
- Connections/permissions: 10
- Jobs: 1
- Notifications/media: 4

Additional protocol: ping/core_info, UI app discovery, observation, actions, screenshots, system keys, job_run/status/cancel, terminal open/stdin/resize/eof/terminate. Semantic and coordinate actions include editing, click, scroll, tap, long press, double tap, swipe, pinch and rotate. Availability and outcome are backend-dependent.

Existing UI: single server status/configuration screen, 750 ms refresh, jobs JSON summary, shared folder, notification/media access, ADB and diagnostics. UX brief proposes Home, Apps, Automation, Tools, Settings. Treat that as a proposal, not approved product direction. User's estimate of <1% visible capacity is not quantified by audit.

Deployment log: 5.1.45 installed, first local connection failed then authenticated server recovered; foreground ChatGPT unchanged in the recorded deployment; one burst device request expired, others returned success; OCR smoke output present. This is prior recorded evidence, not an independent full regression.

## Strategic analysis

- Capability accumulation without product consolidation: rapid issue-driven development can leave overlapping implementations, stale interfaces and incomplete discoverability.
- Product exposure is distinct from actual capability, implementation and product identity.
- Possible identities: Mobile Automation Platform, Android Agent Runtime, Android Capability Platform, Personal AI Device Node, Android Intelligence Layer.
- Working hypothesis: agent-native Android capability and execution platform. Not a user-approved definition.
- Comparative reference projects for further research: DroidPilot, DroidRun/Mobilerun, Tasker, Obtainium, Shizuku, Termux, RDC. Their overlap is conceptual, not evidence of complete replacement or parity.

## Open audit questions

Canonical source and release reproducibility; dependency and license provenance; actual execution-path coverage; interface compatibility; backend selection; constraints and their origins; capability exposure to humans and AI; end-to-end reliability; product definition and UX. Do not equate advertised operations with verified functionality or file count with quality.

## Evidence locations

- ~/AI-Workspace/Repositories/DroidPilot/README.md and LICENSE
- ~/AI-Workspace/Sandbox/DroidPilot-Nova-5.1.1-separation/app/src/main/
- ~/AI-Workspace/Sandbox/DroidPilot-Nova-5.1.1-separation/docs/NOVA-UX-OVERHAUL.md
- ~/AI-Workspace/Logs/droidpilot-r8-deployment.log
- ~/AI-Workspace/Runtime/POCO-Agent/
- Live Android package manager, authenticated core/catalog/jobs/ADB/embedded shell status calls.

Next record: [Audit II](2026-12-15-Audit-II-Runtime-Constraints.md).
