# NOVA — Independent Rebirth Acceptance 01

Date: 2026-12-16, 06:22 ICT onward. Verdict: PARTIAL PASS; full acceptance remains open. No production source edits, merge, deployment, permission changes or messages sent in this review.

## Verified baseline
- Installed 5.1.46-nova, code 106; signed APK SHA256 5583fe4256683ca34ce4baed3e7c7b7eacdab6763b1e42974da261fc13dcb62a matches release artifact.
- Local clean checkout HEAD 9965e7ee3ae6317d5840f62129b2d8dfd265b1a7 and remote rebirth branch match. Main remains b521356; no merge. Source/runtime consolidated in rebirth; 59 of 60 sampled Python/CJS/JSON/patch files match live runtime, ACC-mobile-contract.json differs (private runtime metadata, not fully revalidated).
- Android historical XML reports 35 tests, zero failures/errors/skips. Historical clean build 72 tasks executed, 1m50s. Not rebuilt in this review. Python 9/9 and Node 8/8 independently rerun PASS.

## Independent live checks
- Discovery: 70 native operations, 34 typed operations, 37 aliases, readiness verified. ACC local health PASS 310 ms; repeat request idempotent.
- Eight requests: persistent 90 ms after handshake vs fresh CLI 2064 ms. File roundtrip 131083 bytes: persistent 645 ms vs fresh 3790 ms; byte equality and cleanup PASS.
- Typed resume in new process, deliberate child exit after durable commit, adaptive pause/resume PASS; OBSERVATION_ONLY correctly not goal_verified.
- Embedded virtual display: four console sections, native two-step job with postconditions/list/detail, Vietnamese text and append readback, cleanup, screenshot and ML Kit/Tesseract eng/vie/eng+vie header recognition PASS. This is lab acceptance, not arbitrary app OCR accuracy.
- Console detail workflow via virtual ADB separately PASS: filter job, verify postcondition, compare image checksum, OCR lab text, remove temporary image.
- Interactive PTY PASS: TTY 24x80, UID 2000. Local inference answered arithmetic and Paris correctly; both missed requested short format and outcome_verified=false.
- Final: physical foreground remained ChatGPT at observed checks, only display 0 remained, file bridge restored to 28, 22 job records/0 active. New test receipts retained.

## Blocking defect for full acceptance
Virtual ADB integrated UI test failed 2/2 attempts. First failed after three sections during Device & tools transition. Retry reached all four sections and failed entering lab: requested display 61, returned display 0, window_bounds_verified=false, package matches. Embedded integrated run and separate ADB console run passed. No evidence physical input was dispatched to display 0.

Source candidate: AccessibilityObservation.windowGeometry initializes displayId to DEFAULT_DISPLAY and performs a second windows lookup after root observation; if root.windowId is absent during transition, geometry retains 0 and verified=false. executeUi observe publishes snapshot without rejecting this unverified geometry. This explains observed shape, but exact Android window-race cause is not proven. Codex: preserve requested display identity, resolve observation/geometry consistently, classify unavailable geometry accurately and recover on transitions rather than accept a fabricated physical display or simply weaken assertions. Re-run actual virtual ADB workflow including navigation, native job, Unicode, screenshot/OCR and foreground preservation. Do not add global restrictions or force permanent backend exclusion.

## Scope remaining
N01,N04,N10 representative live checks pass; N02,N03,N05,N07-N09,N11,N12,N13,N15 partially verified by static/offline/live evidence as applicable. N06 non-ARM64 PTY not run; N14 full transitive license review open. No real send, cloud ACC registration, live unbind, locked restart, actual ADB pairing loss or unrelated app installation tested. Full-system acceptance not claimed. See rebirth/docs/rebirth.md and Audit VIII.
