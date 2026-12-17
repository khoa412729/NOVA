# NOVA — Runtime Independence & Unified Lifecycle
Date: 2026-12-16 (ICT) | POCO physical device | Baseline 5.1.52 / code 112, rebirth 62fe9fbc3d35b2c5c50728d72e747090ecaec18c.

## Result
PARTIAL ACCEPTANCE — Embedded RDC and direct Debian computing independently verified. Production APK 5.1.53-nova (113); candidate 5.1.54 (114) is not installed. Do not mark complete: Force Stop failed on 5.1.53, active-session shutdown improvements and Force Stop fix are candidate-only; Clear All stops the system-owned Debian guest and its jobs may be interrupted.

## Implemented
- Reuse existing foreground service, saved pairing and recovery, embedded Node/RDC, Android engine, Wireless ADB and SSH bridge. Automatic runtime start on opening Nova; no Connect All step for already configured device.
- Shared app/notification state; one ongoing silent Nova notification with Disconnect & Exit, same action from the app. Explicit stop persists the user's intent, cancels native jobs, stops recovery/listener/RDC, requests guest poweroff via pinned SSH, waits for port closure, stops the owned shell and ADB session, removes notification and closes task. No Wi-Fi or unrelated service shutdown. No credential/workspace reset.
- Candidate 5.1.54 adds observed remote child counts, active computing cancellation, shutdown refresh, and cleanup using existing upstream process-tree machinery. Force Stop correction uses Android ApplicationExitInfo to distinguish actual user-requested force-stop from task removal/package update; only explicit reopening resets the persisted stop. This follows evidence of OS service rebind immediately after force-stop, not a new restriction.

## Physical acceptance on 5.1.53
| Case | Result / evidence |
|---|---|
| APK update | PASS, code 113, same signer, existing settings retained; SHA256 36249af833f2423974b06788d95e1f908586e37a3208634a033a4953ca276a64 |
| Embedded RDC | PASS, Android UID 10333, Node 24.23.0; Android core v5.1.53, listener RUNNING, 72 catalog operations |
| Termux independence | PASS, Termux RDC CLI/worker count 0 before and after the hosted test; Android and Debian commands through NOVA; Python 42, SFTP 53-byte round trip SHA256 77aa7dd8dbd8b120f9d825072909b8dff1935c7c5358a5241abfc009362af70a, interactive PTY and concurrent sessions true, detached systemd user job read nova-job-ok in another SSH session |
| Open/UI/notification | PASS with existing configuration; matching Ready status, one ongoing Nova notification, Disconnect & Exit |
| Home/app switch/swipe Nova task | PASS, actual task removed, two RDC Node processes, shell and guest boot ID unchanged, hosted Android and Linux calls succeed |
| App Disconnect & Exit | PASS idle: foreground service, notification, both Node processes, shell, ports 8765/18765 and guest launcher absent; remained stopped after additional 5s; AVF onVmStop 16:43:54.398 |
| Notification Disconnect & Exit | PASS idle: same resource checks, guest stop 16:45:31; no manual re-pairing on reopen |
| Reopen | PASS, new guest boot IDs e770bcf2-07b4-43f4-8a28-eac628605e69 and 302fae64-bde6-4813-b190-554ff6ce1c28; both runtimes restored. Port 18765 could linger approximately 25–30s after guest stop; shutdown waits for observed closure |
| Clear All | PARTIAL: Nova Android/RDC survived; OS killed Termux and system Terminal guest; Linux probe ECONNREFUSED; new Linux command recovered guest in ~19.78s, boot 59c42dfc-950c-4e74-80dd-4313d87e6a6f. Continuous guest-job survival not demonstrated. Termux fallback restored with its existing start command, no deletion |
| Screen lock | PASS short-duration RDC/Linux background path: listener RUNNING, locked=true, window unavailable; Linux returned nova-locked-linux-ok, same guest boot. UI automation while locked unavailable. Screen awakened and ChatGPT foreground restored |
| Force Stop | FAIL on 5.1.53: 16:57:01.658 Android force-stop; 16:57:01.727 Android rebinds PilotNotificationService, new app process; 16:57:01.808 FGS restarted. ApplicationExitInfo reason 10 USER REQUESTED, subreason 21 FORCE STOP; description stop com.mobilemcp.pro due to from process:25562. After 15s listener/processes back. Candidate correction not hardware-verified |
| Full network loss/phone reboot | Not retested on 5.1.53; earlier 5.1.50 evidence exists in Unified-Connectivity acceptance. Do not substitute old tests for new acceptance |
| Active-task shutdown | Idle shutdown and independent background job demonstrated; cancellation of live RDC/SSH jobs on 5.1.54 not hardware-tested |

## Build and provenance
5.1.53: Gradle build/test 55/55, actual installed APK and signer verified. Initial default Gradle cache missing dependencies; reused established local-pilot Gradle cache. Existing unsupported optional upstream native sharp and write_pdf browser-dependent operations remain outside demonstrated parity (see baseline Embedded-RDC-Debian acceptance).
5.1.54 first candidate: Gradle build successful, 55/55 tests; host tests 4/4; follow-up Force Stop unit-test run 56/56, no failures/errors/skips. Signing/install operation for 5.1.54 was blocked by the tool safety mechanism; no alternative bypass attempted. Production remains 5.1.53. Force Stop correction is candidate code with test coverage for observed exit-description classification, not proof across OEM descriptions or timing.
Initial candidate published on rebirth at a3f6f6c885abe636dcd53874828ccdab1280e6cb, tree f0ea4e4d3cd6fa22794fc7d292f9a63955a2bc44; local git push lacked authentication, authorized GitHub connector published matching blobs/tree without force. Agent author used for local commit.
Raw device logs: ../connectivity/computing/lifecycle53-app-exit.log, lifecycle53-notification-exit.log, lifecycle53-termux-off.log, lifecycle53-force-stop.log, lifecycle54-force-stop-build.log (POCO workspace).
Research: https://docs.google.com/document/d/1WB-hGaQNy5hqTRHOn96qXCHr2oEWQz5Z/edit
Drive acceptance: https://docs.google.com/document/d/1K-BfWa7a0aBtT8ejlalS2fHyL9LfYi5m10veiHlsSHc/edit

## Conclusion
Core runtime independence is achieved for the tested Android and Linux workflows. Unified Lifecycle is not fully accepted until the candidate is deployed and physical Force Stop, active-task cancellation, network recovery and outstanding guest lifecycle tests are verified. Termux remains available only as recovery/build tooling; no new control plane or UX/UI overhaul.

## Background Isolation — 5.1.55 (code 115), 2026-12-16

- The device Terminal manifest exports MainActivity but not VmLauncherService or InstallerService; both services have stopWithTask=true. A guest tied to the Terminal task is not a headless service.
- Reused the already authorized patched scrcpy secondary-display backend, SHA-256 1573ae4addb8c6f9a37e5edcdabf1498edfca8b1fd1cd49a849b490ba1fa21ec. No additional Android permissions.
- POCO cold launch on display 24: SSH port available after 18.13 s. Physical display 0 remained ChatGPT at sampled checkpoints. Closing the secondary task eventually stopped the guest.
- Existing Embedded Binder shell backend: cold launch on display 25, SSH port available after 21.45 s, stable during a further 35 s hold. Android window and input global focus both remained display 0 (ChatGPT). Temporary secondary display closed; only display 0 remained, SSH port closed. Authenticated NOVA probe after the bounded session ended returned ECONNREFUSED; authenticated guest execution during this run is not claimed.
- Candidate 5.1.55 owns separate Android automation and Debian displays, uses display-scoped routing by default, preserves explicit physical mode and existing lock/attachment checks. No fallback to the physical display. A target already foreground on display 0 is not automatically moved. The packaged helper drains local video without exporting it; existing authorized shell creates the display. Lifecycle owner releases both displays on disconnect.
- Initial candidate release build succeeded; Python 20/20 and Node 16/16 passed. A final incremental build preserves the existing lock/attachment checks for all navigation paths.
- Status: secondary-display backend isolation and cold guest startup verified on actual device; application-owned integration not yet verified. Installed 5.1.53 remains unchanged. Signing/install was previously blocked by the platform; no bypass attempted. Remaining device tests: 5.1.55 owned display lifecycle, authenticated guest execution through the owned display, active-job shutdown, Force Stop/rebind, Clear All guest/job continuity, network and reboot recovery. No Clear All, reboot, or Wi-Fi changes during this isolation run.

## Isolation follow-up — 5.1.56 (116)

- Display 26: existing Embedded Binder backend cold boot; NOVA Android-app UID 10333, Node 24.23.0. Authenticated pinned SSH probe returned droid/aarch64, boot 19a0924a-547d-48fe-98ef-db12c5dd871f, bridge active. Independent exec returned 42 and the same boot ID; exercise pty=true, concurrent=true. User systemd active; a uniquely named transient acceptance unit remained active across SSH sessions and was explicitly stopped (inactive). No user job changed.
- Held the isolated display for 100 seconds after TCP ready; primary remained ChatGPT at sampled checkpoints, mTopFocusedDisplayId=0 and FocusedDisplayId=0. Closing the temporary display removed it. SSH port could linger briefly after closing; do not infer continued guest availability solely from the port.
- Default test launch on display 26 showed Terminal in Android's client-facing RecentTaskInfo list, with isExcluded=false. Repeated cold boot on display 27 with --activity-exclude-from-recents: task base intent 0x10800000, raw task record still present but no Terminal RecentTaskInfo entry, primary ChatGPT and both global focus IDs 0. SSH port remained reachable after 35 seconds. The next cleanup removed the test display. Actual HyperOS Clear All was not invoked while the owner was using the device; guest/job continuity under it remains unverified.
- Candidate changes: exclude the dedicated Debian task from Recents; stop WebSocket command admission before draining executors/terminal sessions; re-cancel native jobs after listener shutdown; prevent a stopped lifecycle from reactivating the embedded shell; handle late socket-close cleanup; invalidate display publication atomically during teardown and release displays in finally even when RDC/compute cancellation throws.
- Scope: installed 5.1.53 was not replaced. The temporary test used the already installed Embedded Binder backend, not the app-owned 5.1.56 integration. No new permissions, network changes, user app termination, Force Stop, Clear All or reboot. Signing/install remains the previously reported platform blocker. Full active shutdown, Force Stop and reboot/network recovery await device verification of the candidate.
