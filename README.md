# NOVA

**Working identity:** An agent-native Android capability and execution platform.

Nova is the successor to DroidPilot: a system for human and AI use of Android device interaction, perception, application lifecycle, computing, data exchange, virtual/background execution and orchestration. This description is provisional, not a finalized product scope or promise of full production readiness.

## Start here

- [Rebirth — consolidated findings and engineering handoff](docs/audits/2026-12-16-Audit-VIII-Consolidation-Rebirth.md)
- [All eight evidence reports](docs/audits/README.md)

The discovery and consolidation briefing is complete. Implementation and end-to-end acceptance remain open. At the last live verification, production was 5.1.45-nova (versionCode 105, protocol 2), with native HEAD 64bf001 and uncommitted release changes. The native source and external Python runtime are still on POCO; this repository currently contains audit documentation, not a complete implementation.

## Codex task — Nova Rebirth

Execute the Rebirth work against the actual current Nova source, preserving working capabilities and delivering a coherent, usable system for human and AI interaction. Read Audit VIII and follow its evidence links as needed; do not repeat the entire discovery audit.

Use the existing source on POCO:
- Native source: ~/AI-Workspace/Sandbox/DroidPilot-Nova-5.1.1-separation
- External runtime: ~/AI-Workspace/Runtime/POCO-Agent

Resolve source/release lineage and make the relevant implementation accessible through this project, retaining applicable license attribution and excluding private credentials, signing keys and personal runtime data. Reuse existing build tooling and verify a build from the consolidated source. Keep the working production artifact recoverable.

Repair verified compatibility defects, especially ACC health, legacy aliases, outdated capability metadata and misleading readiness/outcome states. Reuse the existing persistent transport where appropriate. Investigate checkpoint recovery and overlapping execution paths using evidence, and preserve complementary backends. Do not force a new architecture or remove a working capability because its name or implementation is old.

Turn existing capabilities into usable human workflows and accurate machine-readable interfaces. Use the existing UX brief as an input rather than a fixed screen specification. Preserve the user's preference for background operation without unnecessary foreground disruption. Leave unresolved product positioning, feature scope, branding and distribution choices to the user; continue independent technical work that does not depend on those decisions.

Verify representative real tasks end-to-end and report actual results, source changes and outstanding gaps. Distinguish simulated tests, dispatch, component success and final user outcome. Continue feasible independent branches when a local blocker arises. Avoid new hardcodes, wrappers, approval gates or runtime restrictions that are not required by the user or demonstrated technical/security necessity.

The user decides what Nova should become. Codex owns implementation details. This handoff describes the intended Rebirth work; it does not itself claim that Codex has executed it.

## Status

Audit archive: complete as a discovery brief. Source consolidation, implementation and full functional acceptance: not yet complete. See Audit VIII for the specific verified findings and remaining investigations.
