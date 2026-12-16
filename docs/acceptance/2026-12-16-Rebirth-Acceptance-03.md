# NOVA — Independent Rebirth Acceptance 03: Production Stabilization

Date: 2026-12-16 ICT, starting 09:58. Scope: Production Stabilization only; no Visual Rebirth or UX/UI evaluation. Verdict: PASS for tested stabilization mechanisms, with one initial foreground assertion failure retained and subsequently passing retry. Full stability under all device conditions is not established.

## Baseline
- Installed 5.1.48-nova, versionCode 108, protocol 2, ARM64 R8. Final installed base APK SHA-256 matches signed release: db8d48b9f2f6057e5072c5972c96043b4c5f94eabd3f18b68a3206124cc23c2e.
- Clean local rebirth HEAD and remote branch 905ccc68e7246f2531103e646daba42c2bb87aec; implementation e2400d561acf26379f8d2cda4351682087e0425c. No source changes or merge by reviewer.
- Historical final build XML: Android 51/51, zero failures/errors/skips. Independently reran Python 13/13, Node 11/11 and direct retry checks 6/6. Python ResourceWarning for unclosed SQLite connection during test; no failed test. No fresh source build by reviewer.

## Independent stabilization results
| Mechanism | Direct result |
|---|---|
| Background package replacement | PASS: reinstalled identical signed APK, authenticated version verified in 2.25s including installation/check, no Nova focus entry in deployment check |
| Listener auto-resume | PASS: started from Accessibility lifecycle, existing Session reconnected, auto-resume enabled, no manual Start Server |
| Accessibility unbind/rebind while job running | PASS: generation 1 to 2, settings restored, first receipt preserved, DONE with two receipts |
| Cancel while unbound | PASS: generation 2 to 3, settings restored, CANCELLED with one retained receipt |
| Isolated paired ADB TCP interruption | PASS: display 171 to 172, fresh Clock verified, no action dispatched/replayed |
| Scrcpy child termination | PASS: display 175 to 176, fresh observation, zero replay |
| Embedded decoder termination | PASS: display 177 to 178, fresh observation, zero replay |
| Embedded Clock and Settings | PASS: displays 169 and 170; stopwatch/timer controls, original tab restored, Android release matches getprop, return to overview |
| ADB Clock and Settings first attempt | FAIL: display 168, Clock tab workflow and all ten JPEGs verified; foreground equality assertion failed after display closure, Settings not reached |
| ADB Clock and Settings retry | PASS: displays 179 and 180; complete Clock and Settings workflow, foreground checkpoints and cleanup |
| Local ACC | PASS: health 427ms, replay idempotent |
| Typed checkpoint recovery | PASS: resume across process, deliberate child exit at durable commit, only remaining steps execute |
| Adaptive recovery | PASS: forced pause and live resume; OBSERVATION_ONLY, goal_verified=false |
| File transfer | PASS: 131083 bytes, byte equality, cleanup |

## Capture and performance
Across three Clock runs (including the initial failed foreground check), 30 requested JPEGs were returned and verified for format, display identity, geometry, and coordinate mapping. Final fresh process counters: 51 native capture requests, 21 interval rejections, 21 read retries, zero callback timeouts, internal errors or discarded buffers. The prior Codex report records one recovered actual callback timeout on the final APK; no timeout occurred in this independent run, so timeout-specific recovery was not independently reproduced. Initial ADB foreground failure is retained. Aggregate focus event counts do not identify the cause or establish primary-display interference; the retry passed without modifying assertions.

Eight native queries: persistent 140ms after handshake vs fresh process 3050ms (~21.8x). File roundtrip: persistent 839ms vs fresh processes 5496ms (~6.55x). Single paired measurements, not broad latency guarantees.

## Final device state
Listener RUNNING, auto_resume=true, resume_allowed=true, manually_stopped=false. Accessibility enabled/bound, window available, unlocked, generation 3. Discovery 70 native operations, 34 typed operations, 37 aliases, readiness verified. Only display 0, zero cached secondary displays, 28 bridge files. Native jobs 57 total, zero active: 44 DONE, 11 CANCELLED, 1 historical OUTCOME_UNCERTAIN, 1 historical INTERRUPTED. Foreground ChatGPT at final checkpoint. New test receipts retained. Accessibility component was temporarily removed/re-added only by the lifecycle probes, with original settings verified restored.

## Limitations
Reviewer reinstalled the same release, did not change source, merge or install a different APK. No phone reboot, locked restart, OS force-stop, actual pairing revocation, low-memory death, unrelated application install, real messaging or cloud ACC registration tested. No UX/UI assessment. Existing explicit Stop behavior and internal capture-error recovery have unit-test evidence but were not separately induced on device. Foreground preservation is supported at measured checkpoints, not proven continuously across all apps. The initial ADB assertion failure must not be erased by the successful retry. Stable baseline for tested workflows; not an unrestricted whole-system stability guarantee.

Evidence: live RDC processes 4023, 4464, 12168; installed APK hash and Git refs; Codex report docs/acceptance/2026-12-16-Production-Stabilization.md on rebirth; previous Acceptance 02.
