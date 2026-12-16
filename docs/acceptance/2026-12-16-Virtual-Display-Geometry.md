# Secondary display geometry on POCO

16 December 2026 · [Rebirth Acceptance 01](https://github.com/khoa412729/NOVA/blob/main/docs/acceptance/2026-12-16-Rebirth-Acceptance-01.md) · [Implementation dd00746](https://github.com/khoa412729/NOVA/commit/dd00746cf67b16980a88bb4ca36dbf200842b4e1)

**The reported geometry defect passed device retesting.** On 5.1.47-nova, no successful observation in the retest returned display 0 for a secondary request. Four consecutive integrated ADB runs passed the stronger checks. The record below includes earlier failures and the separate bootstrap issue. This result covers the reported workflow only.

## Cause and fix

The 5.1.46 service selected a root using one Android window list, traversed its nodes and then looked up the root's window ID in a new list. The old geometry function initialized the result to Android's default display. A missing match could therefore publish a secondary root with physical display metadata and unverified bounds. The code establishes this failure path. The precise Android event sequence on display 61 was not recorded.

- [AccessibilityObservation](../../app/src/main/kotlin/com/mobilemcp/pro/service/AccessibilityObservation.kt) takes the root, window ID, actual display ID and bounds from the same Android window before recycling the list. The display manager is queried for that display.
- [WindowGeometry](../../app/src/main/kotlin/com/mobilemcp/pro/service/WindowGeometry.kt) checks identity, bounds, visible intersection, size and rotation. A second sample can invalidate the traversal if the window disappears, moves, rotates or changes identity. It cannot replace the geometry associated with earlier nodes. Partial and floating windows remain supported. The primary display retains its existing root-only read path.
- [UniversalExecutionCore](../../app/src/main/kotlin/com/mobilemcp/pro/service/UniversalExecutionCore.kt) publishes and caches the observation only after validation. A fresh read can wait for a UI change and resample within the original observation and request budgets. Missing roots return `Requested window unavailable`. Unresolved geometry returns `Window geometry unavailable`. Callers can reobserve. Pages remain tied to the original snapshot. The service does not replay actions or redirect input.
- [Window capture](../../app/src/main/kotlin/com/mobilemcp/pro/service/AccessibilityWindowCapture.kt) verifies the same window and geometry after Android returns the bitmap. Geometry is also checked before gestures and screenshots.

## Live evidence

The original integrated ADB script from `9965e7e` passed on display 66. The enhanced [integrated test](../../runtime/tests/device_ui.py) keeps the original assertions and checks the requested ID, verified bounds, rotation and actual display size on every returned wait-loop frame and the screenshot. It also requires the closed display to become unavailable. A temporary failure resets the stability timer.

| Successful run | Display | Verified wait-loop observations | Temporary unavailability |
| --- | ---: | ---: | ---: |
| ADB | 73 | 116 | 9 |
| ADB | 74 | 122 | 9 |
| ADB | 77 | 117 | 10 |
| ADB | 78 | 121 | 9 |
| Embedded Binder | 69 | 108 | 10 |

The last four integrated ADB attempts accounted for 476 valid observations and 37 unavailable responses. All four reached the end of the workflow. The counts exclude the original script, internal service resampling, job-engine observations and screenshots.

Each successful integrated run checked all four console sections, opened the lab on the secondary display, executed a fresh two-step job and verified the postconditions, detail and list. It read back `Kiểm thử tiếng Việt 123`, captured the lab window, cleared the editor, and recognized the lab header via ML Kit and Tesseract with English, Vietnamese and both languages. The primary foreground matched at the workflow checkpoints.

[Console details](../../runtime/tests/device_console.py) passed separately on display 70. The test filtered by job ID, checked the visible postcondition, compared the displayed checksum with the source image, read the OCR dialog and removed the temporary image.

[Paging and transitions](../../runtime/tests/device_geometry.py) passed twice at 900 × 1440 on displays 75 and 76. The two runs verified page continuity and 79 returned observations while polling immediately across navigation. Eleven calls reported temporary unavailability. During development the first probe pressed a moving control and Android rejected the stale node. The probe now also requires the next control to settle before pressing it. It still validates each returned frame from the start of the transition.

### Other outcomes

- Across all eight integrated ADB attempts after the listener was available, five passed. Two stopped at the unchanged foreground assertion while other apps were changing focus. One reached verified job and text readback, then timed out waiting for Android's screenshot callback. These three runs are failures. The four subsequent integrated ADB attempts passed without changing the APK, timeouts or foreground assertions. The isolated screenshot timeout remains unexplained.
- An extra 5.1.46 baseline run before deployment ended with `OUTCOME_UNCERTAIN` at a job click. Its receipt was retained and the action was never replayed. No evidence identifies it as the geometry defect.
- Android reconnected Accessibility after package replacement. The local listener did not automatically resume within the deployment check. Initial client handshakes failed before workflow dispatch. The normal Start Server control was used on a secondary display. Authentication and version checks then passed. No permission or automatic-resume preference was changed. An early background check recorded a focus change between other apps. The final background check recorded zero focus entries.
- ACC health passed at 375 ms. Discovery returned 70 native operations, 34 typed operations and 37 aliases. Cross-process checkpoint recovery, deliberate worker exit after commit, adaptive resume and byte-equal file transfers passed. The final device state showed only display 0, 28 bridge files, no active jobs and all four readiness indicators available.

## Build and repeat

The POCO build executed 72 Gradle tasks, including release lint and R8. The 43 Android unit tests include [eight geometry regressions](../../app/src/test/kotlin/WindowGeometryTest.kt). Nine Python and eight Node tests passed on the device. The 92 tracked build inputs and test files compared between the build directory and the pushed checkout matched byte for byte.

| Artifact | SHA-256 |
| --- | --- |
| Unsigned 5.1.47, code 107 | `ffed068af6940ed659e5780be6986b3a8479d86d430229d19513233a4224a760` |
| Signed 5.1.47 and installed base APK | `fd02be6b1c8eeac3467f445b1e53ea6ace6a29b44febb6b1aeb1629b8f8d9e0a` |
| Signed 5.1.46 fallback rebuilt at code 107 | `94ade46c4f5ecdd12823f465c631c8c8d4d10941acdcaa4740a8d29a9a92afb9` |

Both signatures matched the previous installation's signing identity. The fallback was kept privately and was not installed. See the [build instructions](../rebirth.md#build-on-poco) and [device checks](../rebirth.md#repeat-the-checks). To repeat the additional paging and transition test, run the following in the configured POCO runtime with paired ADB and an authenticated service.

```sh
python tests/device_geometry.py "$(adb get-serialno)" 900 1440
```
