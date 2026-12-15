# Project Nova — Audit VI: UX/UI, Capability Exposure & Human–AI Interaction

Date: 2026-12-15 (ICT). Baseline: installed 5.1.45-nova, versionCode 105, protocol 2; native source HEAD 64bf001 with working-tree release changes. Scope: source-backed UI audit and live read-only capability/status queries. No app launch, foreground change, UI interaction, code change or new APK. Not a visual inspection of the running screen.

## 1. Current UI inventory

Android manifest declares six activities: MainActivity, WirelessAdbActivity, ApkInstallerActivity, TestActivity, NativeInputTestActivity, VirtualInputLabActivity. Only MainActivity is exported as launcher. One XML layout (activity_main.xml); other screens are programmatically constructed. Main layout contains 7 MaterialButtons, 1 switch, 1 disabled port field, 4 cards, 13 TextViews, and nested scrolling. Main buttons: Wireless ADB, Accessibility settings, Start/Stop server, Job dashboard, shared folder picker, notification/media permission, Input diagnostics. Diagnostics modal links Gesture Lab, Native Input Lab, Virtual Input Lab, Install APK, Installer connection and Wireless ADB. This is primarily a setup/status screen rather than a task-oriented console.

MainActivity's only exact advertised capability operation literal is jobs (1 of 69). Other actions call Kotlin methods or Android intents directly, so this is not a percentage of actual UI coverage. Existing UX proposal maps all 69 advertised operations; source/catalog cross-check confirms 69 unique entries. Mapping is not implementation or acceptance.

## 2. Live backend data vs UI presentation

| Domain | Live evidence | Current UI exposure |
|---|---|---|
| Runtime connection | native catalog responds, 69 operations | server state, connection count, fixed local endpoint |
| Jobs | 11 records: DONE 6, CANCELLED 4, INTERRUPTED 1, active 0 | raw summary JSON dialog; no list, individual history, run/cancel workflow |
| App sources | 1 tracked source | no source browser/update manager |
| Installation sessions | 21 sessions | stock APK picker and connection diagnostic; no session browser |
| File bridge | 28 files | shared-folder permission picker; no file browser |
| OCR | bundled ML Kit Latin + advertised Termux fallback | text label only, no image/OCR workflow |
| Notification/media | permission and listener connected | permission settings shortcut; no content/media management UI |
| ADB | native ADB installer available | dedicated pairing/connect/disconnect screen |
| Embedded installer | available, external Shizuku not required | raw installer connection JSON/probe |
| Local AI | APK reports no_model_installed; Termux model exists (Audit III/IV) | no end-user inference UI |

Counts are observed records, not verified independent outcomes. None of the 69 operations requires its own button; low-level chunking and status primitives should be reachable through task-oriented interfaces or developer tools as appropriate. User's estimate of <1% exposure is qualitative; no defensible denominator for percentage is established.

## 3. Concrete UX and semantic debt

- Accessibility label ON uses enabled service list, not actual bound instance; only refreshed in onCreate/onResume, whereas server state is refreshed every 750 ms while visible. Enabled vs bound vs operational must not be conflated; no live service-failure reproduction in this audit.
- Resume switch labels reconnection/update but actual lifecycle semantics need separate verification; onResume triggers resumeServerIfEnabled. Navigation should not itself unnecessarily trigger background work.
- Job dashboard requires MobileAccessibilityService.instance and calls service.handleCommand even though server has a NativeJobEngine route decoupled from accessibility. This is source-confirmed UI dependency; live unbound behavior not tested.
- Installer dialog and job summary use raw JSON. APK installer activity delegates to Android OpenDocument/ACTION_VIEW, not native split/update workflows. The broad lifecycle API is effectively invisible to a human.
- Wireless ADB is a comparatively functional screen: pairing notification/manual, address paste, connect/discover/disconnect, refresh; uses separate worker threads. Status/error text is unstructured; sample network addresses are hardcoded hints, not active endpoints.
- Theme parent Material3 DayNight, but main layout explicitly uses fixed dark backgrounds and text colors; true light-mode experience not demonstrated. Current accent blue (#1B6EF3), proposed graphite/jade is not implemented.
- Log append is local view text truncated at 10,000 chars to last 5,000; no durable cross-runtime timeline accessible through this UI. No live accessibility/text scaling/dark-light visual checks.

## 4. Human–AI interaction: two clients of one system

Human task flows observed as missing or partial from source: track/update an app, inspect installation receipt, locate/import/export a file, OCR selected image, inspect/run/cancel a job, inspect capabilities and actual backend readiness, open an interactive terminal. AI has native protocol and separate Python catalog, but those catalogs drift (Audits II–IV). Humans and AI should not be forced to use the same presentation: machine-readable contracts and discoverability for AI; goal-oriented controls, real status, progress and outcomes for humans. Shared existing backend semantics rather than duplicate business logic. No decision about scope of UI controls, terminal exposure, product identity, or new runtime layer is made here.

## 5. Existing UX brief assessment

docs/NOVA-UX-OVERHAUL.md already proposes Home / Apps / Automation / Tools / Settings, with 69-op coverage across overview/device 7, apps 33, files/OCR 14, connections 10, jobs 1, media 4. Its strengths: task grouping, reuse of backend, explicit difference between dispatch and outcome, real readiness, background lifecycle, optional raw JSON, job detail and ANSI renderer gaps. Its limitations: APK-centered rather than whole Nova, stale local AI statement if generalized beyond APK, no demonstrated reconciliation with Python/ACC/virtual runtimes, no measurement of actual user/AI workflow frequency, no validated product identity. Treat as existing proposal rather than a final architecture. No additional screens or restrictions are mandated by this audit.

## 6. Evidence and remaining scope

Source: active native tree app/src/main/res/layout/activity_main.xml, values/themes.xml, colors.xml, strings.xml, AndroidManifest.xml, MainActivity.kt, WirelessAdbActivity.kt, ApkInstallerActivity.kt, TestActivity.kt, Java VirtualInputLabActivity, service/MobileAccessibilityService.kt, NativeCapabilities.kt, NativeJobEngine.kt, server/WebSocketCommandServer.kt; docs/NOVA-UX-OVERHAUL.md. Live catalog/jobs/apk_tracked/apk_sessions/file_list/apk_installer_connection on 2026-12-15. No personal filenames, notification contents, pairing codes or raw private data collected.

Remaining: visual and interaction verification, screen size/accessibility/localization checks, real task-level usability, whole-system capability map, actual frequency/utility of capabilities for user and AI, product definition and Codex handoff. Audit VI completes source-based UX discovery, not an implemented overhaul or full-system acceptance.
