# NOVA — Independent Rebirth Acceptance 02

Date: 2026-12-16, 09:13 ICT onward. Verdict: PASS for reported geometry defect and tested regression scope. Full production acceptance remains open.

## Baseline and implementation
- Installed 5.1.47-nova, code 107, updated 09:02:20. Installed base APK and signed geometry/Nova-5.1.47-arm64-r8.apk SHA256 match: fd02be6b1c8eeac3467f445b1e53ea6ace6a29b44febb6b1aeb1629b8f8d9e0a.
- Local clean rebirth HEAD and remote branch: 53809b3be290dc5ff7d83ef2ce77c7d650cbee1f; implementation dd00746cf67b16980a88bb4ca36dbf200842b4e1. Main remains separate; no merge performed.
- Inspected fix: root/window/display/bounds acquired together; geometry recheck invalidates stale sample rather than substituting display 0. Fresh observation resamples within existing budget. Pages, screenshots and actions retain frame identity. Test assertions strengthened.
- Runtime source parity sample: 60 matching Python/CJS/JSON/patch files; private ACC-mobile-contract.json differs. Historical build report: 72 tasks executed, 4m26s; 43 Android tests, no failures/errors/skips (8 new geometry tests). Python 9/9 and Node 8/8 independently rerun PASS. No fresh APK build by reviewer.

## Independent device results
| Test | Display | Valid observations | Temporary unavailable | Result |
|---|---:|---:|---:|---|
| Integrated virtual ADB 1 | 79 | 121 | 9 | PASS |
| Integrated virtual ADB 2 | 81 | 113 | 8 | PASS |
| Integrated virtual ADB 3 | 82 | 117 | 4 | PASS |
| Integrated embedded Binder | 83 | 111 | 8 | PASS |
| ADB paging/transition 720x1280 | 84 | 45 | 3 | PASS |
| ADB paging/transition 960x1600 | 85 | 34 | 8 | PASS |

541 validated wait-loop/paging/transition samples, 40 temporary unavailability responses; no wrong display, invalid bounds or geometry assertion failure. Three full ADB trials passed consecutively (351 samples). Each integrated run checked four console sections, job execution with observed postconditions and list/detail, exact Vietnamese Unicode readback, screenshot, ML Kit and Tesseract eng/vie/eng+vie recognition of lab header, cleanup and removed-display unavailability. This is lab OCR verification, not arbitrary image accuracy. Separate ADB console workflow on display 80 PASS (job filtering/details, image checksum, OCR, cleanup).

ACC local health PASS 353 ms and replay idempotent. Discovery 70 native ops, 34 typed ops, 37 aliases, readiness verified. Eight native requests 86 ms persistent after handshake vs 2616 ms fresh process. 131083-byte roundtrip 745 ms persistent vs 4878 ms fresh, byte equality and cleanup PASS. Typed resume, forced child exit after durable commit, adaptive pause/resume all PASS; observation-only does not claim goal verified. PTY PASS TTY 24x80 UID 2000. Final physical foreground ChatGPT at checkpoints; display 0 only, bridge files 28, jobs 34 total/0 active (28 DONE, 4 CANCELLED, 1 INTERRUPTED, 1 OUTCOME_UNCERTAIN). New test receipts retained.

## Remaining issues and scope
Prior 5.1.46 wrong-display failure 2/2 is not reproduced on 5.1.47 under these trials. Codex engineering record separately reports 5/8 integrated ADB attempts passed, two foreground changes and one screenshot callback timeout; later four consecutive passes. It also records listener not auto-resuming after package update, requiring normal Start Server through secondary display. These are not erased by this acceptance; no package replacement, listener restart, unbind, locked restart, actual pairing loss, real send, unrelated app installation or cloud ACC registration was performed here. Non-ARM64 PTY and full licensing review remain open. No claim of universal stable release. No production code edits, merge, deploy, permissions change or message send by reviewer. Prior local inference not rerun in this geometry-focused review.

Evidence: POCO live RDC process 4832 and 8052, source/build inspection, Git refs; Codex record docs/acceptance/2026-12-16-Virtual-Display-Geometry.md on rebirth. Original acceptance 01 retained.