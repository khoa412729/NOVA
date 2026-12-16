# NOVA 5.1.48 on POCO

16 December 2026 ICT · [Acceptance 02](https://github.com/khoa412729/NOVA/blob/main/docs/acceptance/2026-12-16-Rebirth-Acceptance-02.md) · [Source e2400d5](https://github.com/khoa412729/NOVA/commit/e2400d561acf26379f8d2cda4351682087e0425c)

The starting installation was 5.1.47-nova, code 107, with the accepted geometry fix at `53809b3`. The deployed build is 5.1.48-nova, code 108, ARM64, protocol 2. This record separates intermediate builds from the final signed APK. Several builds shared the same version during development.

## What changed

- **Listener.** The POCO resume switch was off on 5.1.47. The earlier Stop path also erased that preference. The historical cause of the off setting is unknown. For this run the existing switch was enabled on a secondary display, read back and left enabled. The default for new installations is unchanged. A separate persisted user stop now takes precedence until Start or explicit re-enablement. The service updates its sticky restart mode on preference changes. Lifecycle triggers share the paired listener logic and stale socket callbacks cannot reset a newer listener.
- **Binding.** Android unbind detaches the runtime immediately, invalidates input, wakes waiters and releases pending callbacks. The next binding gets fresh observations. Each display owns one frame and its pages, which are discarded together on removal. Health and job queries use the existing independent paths during long UI work. The job journal survives a change of binding.
- **Window capture.** The callback transfers a buffer to a worker. A late or abandoned result has one cleanup owner. The worker copies and encodes pixels off the main thread. Interval rejection, callback timeout and Android internal capture errors each allow a single read retry within the original deadline. A retry checks package, display, window, geometry, frame fingerprint and capture eligibility again. Geometry is checked again after capture. The API claims coordinate mapping only when the bitmap dimensions match. Permission, protected-content and invalid-window failures are terminal. Gesture completion that becomes unobservable after dispatch remains pending.
- **Connections.** An idle, previously paired Android ADB client can reconnect before opening a stream. Active streams remain in place. The companion reconnects a closed WebSocket at the next request boundary and restarts a dead helper with a ping. A missing local ADB executable can still select the embedded backend in auto mode. Explicit virtual sessions also handle transport loss. A replacement display cannot inherit a queued tap. A failed or cancelled job keeps its structured receipt on the Python error.

## Device evidence

All four package replacements used `deploy-background.sh` without launching an activity. The first upgraded 5.1.47 and the following three replaced development builds at code 108. Accessibility initiated two starts and the package update receiver initiated two, including the final start. All four authenticated successfully with the original client helper, verified a new helper after deliberate child exit, and preserved the physical foreground at the checkpoints. Each deployment reported zero DroidPilot focus entries. This proves recovery with resume enabled.

| Workflow on the final APK | Direct evidence |
| --- | --- |
| Paired TCP interruption | A private ADB server lost only its own connection to the paired endpoint. The explicit virtual client reconnected, moved from display 132 to 133, reported `REOBSERVE_REQUIRED`, `action_dispatched=false` and zero replays, and observed Clock again. The regular ADB connection stayed available. |
| Clock and Settings | Through Binder on displays 134–135 and ADB on 136–137, observed the selected stopwatch and timer tabs and their controls, restored the original tab, opened About phone, compared Android release to `getprop` and returned to Settings. No alarms or timers were started. Each workflow checked the foreground, removed displays and the live observation cache. |
| Unbind and completion | While a two-step native job waited on Clock on display 138, temporarily removed only the already enabled NOVA component. Ping, health, active job summary and receipt remained available. The original service list was restored and compared. The binding generation advanced from 1 to 2. After the timer became visible the job reached `DONE` with two observed steps and the original first receipt. |
| Unbind and cancellation | On display 139 cancelled while unbound. The final journal and response agreed on `CANCELLED` with one retained step and partial status. Service settings matched and generation advanced from 2 to 3. |
| Video client loss | Terminated the test session's scrcpy child and, in a separate run, its embedded decoder. The two sessions recreated displays 140 → 141 and 142 → 143, reobserved Clock, reported zero replay and released their displays. |

## Failures encountered

An early embedded Clock burst hit the Android capture interval, then missed the next callback. A shared retry flag had exhausted recovery. With independent handling a later actual timeout recovered. Another intermediate embedded burst failed with Android internal error 1, which led to the explicit internal-error branch. The Android framework cause of missing callbacks is undetermined. The tests keep these failed trials separate from the final results.

The first two lifecycle probes polled before the job journal existed and stopped at `NOT_FOUND`. Their jobs were cancelled. The corrected probe waits for initial publication and requires the original receipts, job identity, observed state, binding generation and service settings to match. It retains the native error data for cancelled work.

## Regression evidence

The [integrated UI](../../runtime/tests/device_ui.py), [console](../../runtime/tests/device_console.py), [paging](../../runtime/tests/device_geometry.py) and [receipt](../../runtime/tests/device_receipts.py) tests were carried over without edits. The penultimate APK passed all three ADB runs, Binder, console, both paging sizes and receipts. The 523 validated wait-loop and paging samples on that build are excluded from the final APK counts below.

The final APK passed two full Clock and Settings workflows per backend. The second pair used displays 148–151. Across four Clock sessions, 40 JPEGs passed format, geometry and coordinate-mapping assertions, including unpaced bursts. One actual callback timeout recovered under the same request on display 136. Android internal error 1 did not recur on this APK. Its classification was checked in unit tests, so the internal-error recovery branch still lacks a direct successful device reproduction.

| Final integrated or paging run | Display | Verified observations | Temporarily unavailable | Result |
| --- | ---: | ---: | ---: | --- |
| ADB | 144 | 111 | 11 | PASS |
| Embedded Binder | 145 | 112 | 9 | PASS |
| ADB paging 960 × 1600 | 147 | 41 | 4 | PASS |
| ADB | 152 | 122 | 11 | PASS |
| ADB | 153 | 109 | 9 | PASS |
| ADB paging 720 × 1280 | 154 | 43 | 3 | PASS |
| **Total** | | **538** | **47** | **PASS** |

All 538 returned observations passed the original geometry checks. Temporary unavailability interrupted the stability wait, and each workflow resumed on its intended display. No successful secondary observation reported display 0. These counts exclude screenshots and internal service reads.

The integrated workflow checked the four console sections, a native job with observed postconditions, receipt list and detail, exact Vietnamese text readback, a window screenshot, editor cleanup, ML Kit and Tesseract in English, Vietnamese and combined mode, foreground preservation and rejection of observations after display release. The separate console run on 146 verified receipt filtering, checksum, visible OCR output and deletion of the temporary image.

Discovery returned 70 native operations, 34 typed operations and 37 aliases. Local ACC health took 297 ms and replay was idempotent. Eight queries took 93 ms on the established connection and 2,934 ms with fresh processes. A 131,083-byte transfer took 1,054 ms persistent and 5,929 ms with fresh processes. Both verified exact bytes and cleanup. These are single observations on POCO. Typed cross-process resume, forced worker exit after durable commit and adaptive resume passed. The adaptive result remained `OBSERVATION_ONLY` with `goal_verified=false`.

The final process recorded 72 Android window capture requests, 27 interval rejections, one callback timeout and 28 guarded read retries. All 44 requested JPEGs were returned, including the four integrated screenshots. No late buffers were observed on the final APK. Timeout, late ownership transfer, interruption and unbind cleanup are also covered by unit tests.

## Final device state

The listener was running from package replacement. Accessibility was bound at generation 3. Transport, semantic interaction, visual capture and editing were ready. Both ADB and embedded shell probes verified their outcomes. The Android ADB client reported one recovery and none pending. PTY verified a terminal at 24 × 80 and UID 2000. The final background check authenticated with zero focus entries.

Only display 0 remained, with zero cached secondary observations. The bridge returned to 28 files. The native journal held 52 jobs with zero active, 41 done, nine cancelled, one historical interruption and one historical uncertain outcome. The last two counts were unchanged from baseline. The activity count describes native jobs only.

## Build and repeat

The release was built on POCO with the existing offline Gradle environment, native aapt2, release lint and R8. The final incremental run executed 14 tasks with 58 up to date. All 51 Android unit tests passed without skips. The POCO checkout and device staging directory matched on 89 tracked build inputs and all 27 files changed by the implementation commit. The live runtime matched 64 tracked Python, Node, JSON and patch files. Only the two release fields were updated in its private contract. The Python suite passed 13 tests, Node passed 11, the direct retry checks passed six cases and the separate offline runtime self-test passed 18 checks.

| Artifact | SHA-256 |
| --- | --- |
| Unsigned 5.1.48 | `0b496d890f4fd06315ef080fdd293d521dc9df90e4f0b5e930aedaed1d6a1781` |
| Signed 5.1.48 and installed base APK | `db8d48b9f2f6057e5072c5972c96043b4c5f94eabd3f18b68a3206124cc23c2e` |
| Private 5.1.47 fallback rebuilt at code 108 | `bd9dec47cfde9bcdf0e5e900ad95ad6f74e1e7cbd9968c563d1b454b140306d8` |

Both signed artifacts match the existing signer. The fallback remained uninstalled. Private backups, installation keys, endpoints, tokens and raw images stay on POCO.

Run the following from the configured POCO runtime on an unlocked device with the paired TCP endpoint selected and the target apps off the physical foreground. The Clock and Settings selectors are for the Vietnamese HyperOS apps on this POCO. They appear only in device tests. The TCP test starts and stops a dedicated local ADB server. The two binding tests briefly remove the enabled NOVA service and restore it in a cleanup block. These tests leave native job receipts.

```sh
serial=$(adb get-serialno)
python tests/device_production.py "$serial"
python tests/device_production.py "$serial" --embedded
python tests/device_transport.py "$serial"
python tests/device_recovery.py "$serial" rebind
python tests/device_recovery.py "$serial" cancel
python tests/device_recovery.py "$serial" adb
python tests/device_recovery.py "$serial" embedded
```

The device trials cover an unlocked POCO with existing pairing and resume enabled. They did not revoke pairing, reboot the phone, force-stop the package, test a locked restart or induce Android low-memory process death. Explicit Stop behavior was checked in policy tests. No real message was sent and no unrelated app was installed. Foreground comparisons apply at the measured checkpoints.
