# Project Nova — Audit VIII: Consolidation, Product Identity & Rebirth

Date: 2026-12-16 (ICT). Synthesis of Audits I–VII. Current live baseline rechecked: installed 5.1.45-nova, versionCode 105, native HEAD 64bf001 (5.1.44), unchanged dirty source tree. All seven earlier reports located on POCO, GitHub and Drive. This is an engineering/product decision brief and handoff, not a new full acceptance run or implementation authorization. User retains product direction; ChatGPT analyzes/reviews; Codex implements.

## 1. System identity: descriptive facts versus product decision

DroidPilot upstream provided an Android Accessibility/MCP/WebSocket bridge. Nova now includes native application lifecycle management, file bridge, device/notification/media capabilities, embedded shell/Binder, wireless ADB, terminal transport, Python perception and orchestration, virtual sessions, durable execution and experimental local inference. Evidence does not establish that all functionality is production-ready.

Working descriptive identity: an agent-native Android capability and execution platform. This is not a user-approved final product positioning. The name Nova already reflects the user's decision to move beyond DroidPilot. Product scope, branding and target users remain user-led.

Possible product boundaries (not exclusive and not mandatory alternatives):
- Android automation app: native device interaction and task-oriented human controls.
- Android agent runtime: machine-readable capabilities, execution, perception and recovery for external AI.
- Personal AI device node: integration with POCO, Zenny, ACC and personal AI OS; device-local execution and data interoperability.
- Broader Android operations platform: application lifecycle, local computing, files, device tools and automation exposed to humans and AI.
These describe different emphasis, not four products to build. Existing evidence supports capabilities relevant to each; user demand and deployment targets determine scope. Local general-purpose AI planning is not an established capability or a prerequisite for any of these identities.

## 2. Consolidated capability map

| Domain | Existing implementation | Evidence and gaps |
|---|---|---|
| Interaction | Native UI observe/act, gestures, semantic input, Python editors/navigation | Existing implementation; legacy commands drift; real task outcomes uneven |
| Perception | UI tree/window capture, ML Kit, Tesseract eng/vie, template matching, visual fusion | Tesseract executes all 3 language modes; comparative accuracy unmeasured |
| App lifecycle | Native stock, ADB and embedded installers, sources/download/update/schedules/receipts | 21 session records, 1 tracked source; no broad new install acceptance |
| Computing | Binder shell, terminal transport, PTY, Termux, llama.cpp | Binder probe verified UID 2000; PTY full session and local reasoning unproven |
| Data | Native file bridge, shared tree, Python transfer/OCR, peer adapter | 28 bridge files; tree permission ungranted; transfer overhead candidate |
| Device/connectivity | Loopback WS, persistent session, ADB, notifications/media, ACC adapter | 10 read-only API checks passed in II; ACC health false negative in III |
| Virtualization | VirtualSession and LocalVirtualSession subclass, route selection | Physical/virtual route selection tested; actual fallback and complete virtual tasks remain open |
| Orchestration | Recipes/graphs, gateway, unified/adaptive/goal runtime, native jobs | 31/34 typed ops have historic PASS receipt; not independent production rate |
| Experience | Android setup UI, machine catalog, Python catalog | 69 native ops mapped by existing UX proposal; 7 main buttons; incomplete whole-system exposure |

These are conceptual domains, not new services, folders or mandatory middleware. Native 69 operations, Python 34 operations and native four job step kinds are different abstractions; no additive unique capability count.

## 3. Consolidated findings register

| ID | Finding | Evidence class | Source audit |
|---|---|---|---|
| N01 | ACC health checks protocol 1 and -local although production is protocol 2/-nova | Reproduced live, 545 ms ERROR vs synthetic 7/7 PASS | III |
| N02 | 17 of 37 Node aliases target absent native router commands; Python allowlist excludes some current aliases | Static mapping plus two Python rejection and one direct Node failure | II |
| N03 | Local model wrapper accepts EOS-only output as PASS | Reproduced live twice | IV |
| N04 | Fresh Node process per request incurs overhead | Local 5+5 ping comparison, median 289 vs 3 ms, total 1625 vs 315 ms | IV |
| N05 | Installed binary matches signed R8 artifact but source release not fully committed | SHA256 match, signature verified, Git inspection | V |
| N06 | Universal APK includes four library ABIs but only ARM64 PTY helper | ZIP and source inspection, non-ARM64 not run | V |
| N07 | Job dashboard still requires bound Accessibility instance despite decoupled job route | Static source, no unbound live test | VI |
| N08 | Accessibility ON label checks enabled, not bound/operational | Static source | VI |
| N09 | Python catalog retains Shizuku/RISH wording; native catalog lacks Termux model | Static and live status discrepancy; embedded shell lazy probe PASS | II–III |
| N10 | Typed intermediate outputs lost across checkpoint pause; adaptive graph lacks resume | Static source, not live reproduced | II–IV |
| N11 | Broad human task flows absent from legacy UI | Source and live backend data | VI |
| N12 | Execution journals mix testing, nested work and real tasks; outcome labels nonuniform | Journal aggregates, no comprehensive provenance | IV, VII |
| N13 | Source and runtime live in separate local trees, no full release reproduction | Source inspection; clean rebuild not run | I, V |
| N14 | License/NOTICE/provenance incomplete, vendor Shizuku artifacts appear unused | Static inspection; no infringement or safe-deletion conclusion | V |
| N15 | Multiple engines and perception/input adapters overlap | Static responsibility analysis; equivalence not proven | II, IV, VII |

## 4. Reconciled assumptions and assets to preserve

- Idle embedded shell disconnected is not a failure: on-demand probe verified Binder bootstrap, shell UID, UTF-8 stdin, child lifecycle and termination in 1035 ms with foreground unchanged (III).
- External Shizuku is not required by current installer status; legacy alias routes embedded installer. Do not remove embedded Binder because of obsolete names.
- Tesseract Vietnamese data is present in native-tessdata even though default language listing reports only eng. Three OCR modes ran; preserve language coverage rather than force migration.
- Local AI is installed in Termux, not APK. Inference execution verified; useful reasoning not established. No claim that no model exists system-wide or that model must be replaced.
- Existing persistent Session is already used by unified/goal/adaptive CLI and gateway. Optimize remaining per-call consumers if appropriate; no new transport required by evidence.
- LocalVirtualSession inherits VirtualSession. Shared implementation exists; avoid counting it as a full duplicate.
- 31/34 gateway ops have recorded historical PASS; absence of three in sampled receipts is not proof of dead code. 229 inspected top-level code/backup files had distinct hashes; functional redundancy remains possible.
- Preserve current working binary, user-approved foreground preference, Android permission/security boundaries, legitimate authentication, source integrity and applicable license attribution. Do not preserve arbitrary prior restrictions just because they exist in code.

## 5. Decision-ready engineering work packages

These are candidate work packages derived from findings, not newly imposed product rules, approval gates, required sequence or automatic permission to implement. User decides scope. Codex may choose simpler technical means.

A — Source and release continuity (N05,N06,N13,N14): reconcile current APK/native source/client/runtime lineage; preserve working artifact and version history; assemble an accessible source tree and documented build inputs; identify applicable licenses and secret-free publishable material; reproduce a build from the resulting source where feasible. Verify with actual artifact/build evidence, distinguish reproducible functional build from bit-for-bit reproducibility. No requirement to move all local state or binary caches into Git.

B — Contract and readiness reconciliation (N01,N02,N07,N08,N09): repair consumers against real protocol and capabilities; reconcile old alias names; report enabled/bound/available/operational distinctly where meaningful; retain lazy initialization. Demonstrate ACC live health and representative affected calls, not only synthetic selftests. No blanket new allowlist or approval layer.

C — Execution and transport (N03,N04,N10,N12,N15): reuse existing session in suitable repeated-call paths; distinguish local process success from goal outcome; preserve verified checkpoint progress and resolve intermediate dependency loss/recovery where feasible. Compare actual failure modes and real workload performance; do not indiscriminately merge complementary engines or replay uncertain side effects.

D — Capability exposure and experience (N07,N08,N11,N12): reconcile whole-system machine discovery and human task flows with actual available backend data; existing UX brief is an input, not final approved navigation. Show useful app lifecycle, jobs, data and tooling capabilities according to user-defined product scope; reuse working logic and avoid forcing human UI to mirror primitive API structure.

E — Real-world end-to-end evidence: choose representative user-requested tasks (app install/update, background application navigation, text entry, capture/OCR, file exchange, multi-step execution) and verify actual desired outcome; include messaging only with explicit user-authorized target/content for a real send. No global test-count target or arbitrary timebox; scope testing to actual change/risk. Existing unresolved areas: full PTY, virtual fallback, process interruption recovery, clean build, provenance, native utilization, real visual UX.

## 6. Product and engineering decisions remain distinct

User decisions: intended product boundary, which workflows deserve first-class UX, whether local inference is product functionality or internal experiment, naming/brand and distribution targets. No fixed screen count, model size, supported ABI expansion, architecture split or feature deletion assumed. Existing user requirements: foreground preservation by default; no gratuitous self-imposed restrictions; public NOVA repository; audit reports on POCO/GitHub/Drive.

Engineering autonomy: identify source truth, reuse existing components, repair contract drift, choose efficient implementation, test and document actual behavior. No new policy engine, constraint manager, middleware, or approval framework needed solely to enact these principles. Distinguish platform/security requirements from inherited application-specific constraints. No production changes made by Audit VIII.

## 7. Codex handoff

Read this brief and the linked evidence reports. Inspect current source and installed baseline rather than assuming repository contents equal production. Work toward the user-selected outcomes in the work packages; fix proven defects at their root, retain valuable existing behavior and use existing working backends. Treat source hypotheses as investigation tasks, not verified bugs. Avoid accumulating wrappers, redundant engines or hardcoded limits without user requirement or demonstrated technical necessity. Report actual changes and end-to-end evidence, including unresolved failures and decisions. If one branch is blocked, continue independent authorized work. Do not claim full acceptance from fixture tests alone.

## 8. Audit disposition

The discovery and consolidation briefing phase is complete enough to support user-led Rebirth decisions and Codex handoff. Full system functional acceptance is NOT complete. No source, APK, runtime configuration or permissions changed in this audit. Remaining investigations are tracked in the relevant work packages rather than creating an indefinite series of new audit documents. This file is not authorization to change product scope or publish source; the existing public repository currently holds audit docs.

## Evidence index

- [Audit I — System Discovery](2026-12-15-Audit-I-System-Discovery.md)
- [Audit II — Runtime & Constraints](2026-12-15-Audit-II-Runtime-Constraints.md)
- [Audit III — Backend Integration](2026-12-15-Audit-III-Backend-Integration.md)
- [Audit IV — Execution & Intelligence](2026-12-15-Audit-IV-Execution-Intelligence.md)
- [Audit V — Source & Build Provenance](2026-12-15-Audit-V-Source-Build-Provenance.md)
- [Audit VI — UX & Capability Exposure](2026-12-15-Audit-VI-UX-Capability-Exposure.md)
- [Audit VII — Capability Utilization](2026-12-16-Audit-VII-Capability-Utilization.md)

Live baseline and archive existence rechecked on POCO and connected GitHub/Drive on 2026-12-16. Current source: ~/AI-Workspace/Sandbox/DroidPilot-Nova-5.1.1-separation; external runtime: ~/AI-Workspace/Runtime/POCO-Agent. Audit archive: ~/AI-Workspace/Knowledge/Project-Nova/Audits/; GitHub khoa412729/NOVA/docs/audits/; NOVA Drive folder. No raw credentials, private data or signing material included.
