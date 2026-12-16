# NOVA

NOVA brings Android device interaction, application management, perception and job execution into one project. The Android app provides the on-device tools and authenticated local service. A companion runtime in Termux adds typed plans, file exchange, offline inference and virtual displays.

**POCO runs 5.1.57-nova** (version code 117, protocol 2). The **NOVA** device in Desktop Commander runs in the Android app. It can run Linux tasks in Android's Debian Terminal VM. **POCO** still runs the original Termux companion. See [Accessibility and routing](docs/acceptance/2026-12-16-Accessibility-Routing.md), [embedded RDC and Debian setup](embedded/README.md), [on-device acceptance](docs/acceptance/2026-12-16-Embedded-RDC-Debian.md), [setup and reboot evidence](docs/acceptance/2026-12-16-Unified-Connectivity.md) and the [5.1.48 production record](docs/acceptance/2026-12-16-Production-Stabilization.md). See the [secondary display fix](docs/acceptance/2026-12-16-Virtual-Display-Geometry.md) and the [original engineering record](docs/rebirth.md) for earlier evidence and build instructions.

## Use the Android app

Open **Workspace** in DroidPilot Nova. The existing package and update identity are preserved.

| Task | Where to go |
| --- | --- |
| Find a project, track its releases, inspect updates or check an installation | **Apps & updates** |
| Review a job's steps and observed results or cancel running work | **Job history & receipts** |
| Verify a file, read image text or exchange files with an Android folder | **Files & text recognition** |
| Inspect device connectivity, media, notifications, shell availability and the native catalog | **Device & tools** |

The home screen shows service status and distinguishes an enabled accessibility service from an active connection and an available window. The paired listener can enumerate apps, run native capabilities and retrieve job receipts during a binding gap. Window actions distinguish a disabled setting from an enabled service waiting for Android to reconnect. When a job needs a UI observation, it can wait within the original step budget. Status and cancellation stay available.

Enable **Resume paired server after reconnect or update** to resume an already paired listener after unlock on boot, an app update or Accessibility reconnect. **Stop** pauses it across lifecycle events while retaining the preference. **Start Server** clears that pause. Disabling automatic resume leaves the current session running.

## Choose a runtime

Select **NOVA** in Remote Desktop Commander for the app's persistent private workspace. The default shell is Android's app shell. Run these commands there. The Debian commands use the previously enrolled guest account through Android Terminal's local port forward.

```sh
node "$NOVA" android core
node "$NOVA" android capability '{"op":"computing","action":"status"}'
node "$NOVA_TERMINAL" -c 'id -u' </dev/null
node "$NOVA" exec 'python3 --version && git --version'
node "$NOVA" pty 'bash -i'
```

**Device & tools → NOVA RDC** controls the app's remote client. **Debian · Linux Terminal** controls VM startup and provides an SSH check. Use **POCO** for the existing Termux workspace, typed plans, model files, Android builds and the existing virtual display workflows. Each device has its own home, processes and RDC enrollment.

## Connectivity on POCO

**Device & tools → Kết nối nền** shows native ADB, Embedded Shell and the age of the last Termux report. The remote process indicator is local evidence. A successful command from ChatGPT verifies the cloud connection. **Wireless ADB → Tự kết nối** controls preparation of the shell and restoration after boot or a Wi-Fi return. Android controls network trust and pairing.

From the configured Termux account, `~/bin/nova-connect status` reads a summary without changing connections. `ensure` reconnects the companion ADB client using the live local address discovered by Nova. `restore` requests the opted-in Android wireless recovery as well. `pause` stops the supervised RDC client and suppresses automatic restart. Run `start` locally to resume it. The control panel and start widget use the same runtime.

## Use the runtime

On the configured POCO, start in `~/AI-Workspace/Runtime/POCO-Agent`. In a checkout, use [runtime/](runtime/) and `npm ci --ignore-scripts`. Offline discovery works before device setup. For live requests, the local client reads `droidpilot.token` from its runtime directory. Keep the token in private storage. The endpoint is authenticated loopback on port 8765.

```sh
python unified_runtime.py --capabilities
python unified_runtime.py --discover
node droidpilot.cjs core
python unified_runtime.py --native-cap '{"op":"catalog"}'
python unified_runtime.py --native-cap '{"op":"job_list","offset":0}'
python unified_runtime.py --execute '[{"id":"ready","op":"interaction_status","args":{}}]'
```

- `--capabilities` describes the typed interface. `--discover` adds local dependencies, connection state, the native catalog and current readiness. The typed operations, native operations and [client aliases](runtime/commands.json) overlap.
- `--resume ID PLAN` and `--adaptive-resume ID GRAPH` take the original JSON. Each completed step leaves a receipt. Pending typed values are encrypted using a local key and discarded after their last dependency. Keep `.nova-checkpoint.key` together with the private runtime when migrating pending work.
- `--auto-session SERIAL PACKAGE` selects a secondary display through paired ADB or the embedded shell. If the target is already active on the physical display, request `--physical-session` explicitly to work there. Use `--virtual-session` or `--local-session` for explicit transport selection.
- `core` reports listener startup source and policy, the current Accessibility binding generation and counts for window captures, retries and recovered callbacks. Counters reset with the Android process.
- A persistent session reconnects for the next request. When a display is recreated, use a fresh observation before acting. A `REOBSERVE_REQUIRED` response with `action_dispatched=false` confirms the requested input was withheld. If delivery is uncertain, check the job receipt or observe the actual app state before deciding what to do.
- `--local-ai '{"prompt":"What is the capital of France?"}'` uses the installed llama.cpp model with automatic chat template selection. Set `"mode":"completion"` for raw completion. Generated text is advisory.
- The optional Messenger self profile uses `NOVA_SELF_NAME` or a private `messenger.local.json` with a `name` field. The [local ACC adapter](runtime/ACC-mobile-contract.json) has no send action.

## Build and test

Use JDK 17, Android SDK 34 extension 12, build-tools 34.0.0 and the pinned Gradle 8.5 wrapper. Point `ANDROID_HOME` or an untracked `local.properties` at that SDK. The six embedded ADB dependencies are checked against [adb.sha256](adb.sha256). Existing matching files can be reused offline.

```sh
bash tools/prepare-adb.sh
bash gradlew :app:testDebugUnitTest :app:assembleRelease
(cd runtime && npm ci --ignore-scripts && npm test)
python -m unittest discover -s runtime/tests
node client/retry-test.cjs
```

The default build omits the optional Node payload. For the deployed variant see the [ARM64 packaging instructions](embedded/README.md#build-the-embedded-variant). On Termux use the native `aapt2` override shown in the [build and device guide](docs/rebirth.md#build-on-poco). Release output is unsigned. The device's signing identity, personal profiles, files, journals, private endpoints, model weights and runtime caches stay outside Git.

## Project history

- [Rebirth implementation and device evidence](docs/rebirth.md)
- [Audit VIII, the original consolidation brief](docs/audits/2026-12-16-Audit-VIII-Consolidation-Rebirth.md) and [evidence archive](docs/audits/README.md)
- [Native commit history before consolidation](LINEAGE.txt), [upstream MIT license](LICENSE.DroidPilot) and [third-party notices](app/src/main/assets/notices/NOTICE.txt)

Audit reports describe the state at the time of each investigation. Branding, product scope and distribution remain owner decisions.
