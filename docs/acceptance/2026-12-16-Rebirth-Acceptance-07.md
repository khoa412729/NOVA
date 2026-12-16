# NOVA — Independent Acceptance 07: 5.1.57 runtime and routing
2026-12-16 ICT, 19:53 onward. Verdict: PASS for installed artifact identity, direct embedded runtime, embedded ADB/Binder shell and tested secondary-display workflows; PARTIAL for whole unified lifecycle and independently tested binding-gap behavior.

## Installed artifact and source
- Android package com.mobilemcp.pro, 5.1.57-nova/code 117, last update 19:44:58 ICT; only base.apk reported.
- Installed SHA-256 2246bb2368f0f5615d37b3c23ca5d6aa93bf7c9c87e6681a1a13b649b5642fde matches the deployment record on rebirth at 426ea797bc09242223a873a2c56441ea19e0cc32. Main at inspection 07932927c854ab505ae80bd97abc8658c62d6773. Source-to-APK reproduction not independently rebuilt.
- Source diff removes the global MobileAccessibilityService.instance gate from WebSocketCommandServer, uses application-context routeCommand, distinguishes disabled and unbound, and waits for binding only when native job UI observation requires it. Deployment report records controlled disable/rebind, receipt replay, cancellation, deadline and tests (61 Kotlin, 20 Python, 16 Node, 6 retry cases). Independent reviewer did not repeat the service disable/rebind cycle or isolate enabled-but-unbound on hardware.
- No 5.1.57 APK visible in shared Download during inspection; latest NOVA release file visible there is 5.1.56. No export performed in acceptance.

## Direct evidence
- NOVA RDC request executed on Android app UID 10333, app-private HOME, Node v24.23.0 ARM64 with binary symlink into installed APK native libraries. Legacy POCO RDC also online under Termux UID 10439, not stopped.
- NOVA hosted CLI independently reported 5.1.57/core protocol 2, listener RUNNING/start_source=package_update, auto_resume=true, Accessibility enabled/bound, generation 3. Debian Python sum 5050, Git 2.39.5, aarch64; Android terminal returned UID 2000.
- Native ADB client libadb-android 3.1.1 connected, auto_reconnect=true, recovery_count=1. Embedded Binder shell probe connected, verified stdin roundtrip, child exit and UID 2000; binder_version_code=117. 159 launchable apps.
- Computing runtime ready, enrolled, RDC connected, Debian configured on managed display 4. Native job journal 65 total, 0 active: 48 DONE, 13 CANCELLED, 2 FAILED, 1 OUTCOME_UNCERTAIN, 1 INTERRUPTED (historical totals, not a success rate).
- Independent actual workflow: python tests/device_production.py embedded --embedded completed exit 0 in 23.07s. Clock display 11, five JPEGs, four retries, stopwatch/timer/original tab verified. Settings display 12, Android release matched getprop, returned to overview. Post-run display inspection showed only physical ChatGPT display 0 and Debian display 4; primary remained ChatGPT at checkpoints. Capture counters after test: requests 26, callback_timeouts 1, interval_rejections 10, timeout_recoveries 1, internal_errors 0, internal_recoveries 0, read_retries 11, discarded_buffers 0. Initial invocation omitted mandatory positional serial and was immediately corrected; no device action from failed invocation.
- No broad claim about every Android app or continuous physical foreground monitoring.

## Outstanding
- No independent disable/rebind, full network loss, locked recovery, cold reboot, Clear All, force stop, active-job shutdown or Disconnect & Exit test this round. Current phone use was preserved and no Termux shutdown induced. Runtime independence under actual loss of Termux remains unverified here.
- UX/UI not accepted; release APK missing in shared Download. No code changes, permissions changes, install, reboot, or merge by reviewer.
- RDC processes: NOVA 22892,22959,23355,23666; POCO 22921,23004,23148,23308,23388,23504,23959,25683.
