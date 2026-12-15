# Project Nova — Audit archive

Canonical audit documentation location: ~/AI-Workspace/Knowledge/Project-Nova/Audits/
This archive is independent of versioned Sandbox directories.

| Record | Scope | Status |
|---|---|---|
| [Audit I](2026-12-15-Audit-I-System-Discovery.md) | System discovery, baseline, architecture, product identity | Partial full-system audit |
| [Audit II](2026-12-15-Audit-II-Runtime-Constraints.md) | Runtime compatibility, dependency graph, constraints, backend drift | Partial full-system audit |
| [Audit III](2026-12-15-Audit-III-Backend-Integration.md) | Backend availability, ACC integration, OCR, discovery | Partial full-system audit |
| [Audit IV](2026-12-15-Audit-IV-Execution-Intelligence.md) | Execution architecture, local intelligence, transport and outcome semantics | Partial full-system audit |
| [Audit V](2026-12-15-Audit-V-Source-Build-Provenance.md) | Source identity, build architecture and provenance | Partial full-system audit |
| [Audit VI](2026-12-15-Audit-VI-UX-Capability-Exposure.md) | UX/UI, capability exposure and human–AI interaction | Partial full-system audit |
| [Audit VII](2026-12-16-Audit-VII-Capability-Utilization.md) | Utilization, redundancy and real-world value | Partial full-system audit |
| [Audit VIII](2026-12-16-Audit-VIII-Consolidation-Rebirth.md) | Consolidation, product identity, Rebirth and Codex handoff | Synthesis complete; E2E acceptance open |

**Rebirth entrypoint:** [Audit VIII](2026-12-16-Audit-VIII-Consolidation-Rebirth.md). Consolidated findings, candidate work packages and user-led product decisions. Discovery briefing is complete; full system acceptance remains open.

## User-requested documentation practice

After each audit, save a separate Markdown record in this directory and update this index. Keep previous records; distinguish observed evidence, static inference, hypotheses, actual changes, verification and unresolved issues. Use a date and audit number in the filename. Record source paths and baseline versions where available. Do not report unexecuted tests as PASS. This is a documentation convention, not a runtime restriction or approval gate.

ChatGPT analyzes and verifies; Codex executes technical changes; the user decides product goals and scope.

The first two records are reconstructed from the actual Audit I/II conversation and tool results on 2026-12-15. They are not newly executed audits. Audits III–VII contain new live evidence; Audit VIII consolidates findings and rechecks the live baseline. No implementation work was performed to create this archive.
