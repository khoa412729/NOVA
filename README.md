# NOVA

NOVA brings Android device interaction, application management, perception and job execution into one project. The Android app provides the on-device tools and authenticated local service. A companion runtime in Termux adds typed plans, file exchange, offline inference and virtual displays.

**Rebirth on POCO** runs `5.1.47-nova` (version code 107, protocol 2). The installed ARM64 APK matches the signed device build by SHA-256. See the [secondary display fix and device retest](docs/acceptance/2026-12-16-Virtual-Display-Geometry.md) for the latest results and the [original engineering record](docs/rebirth.md) for build instructions, recovery and source history.

## Use the Android app

Open **Workspace** in DroidPilot Nova. The existing package and update identity are preserved.

| Task | Where to go |
| --- | --- |
| Find a project, track its releases, inspect updates or check an installation | **Apps & updates** |
| Review a job's steps and observed results or cancel running work | **Job history & receipts** |
| Verify a file, read image text or exchange files with an Android folder | **Files & text recognition** |
| Inspect device connectivity, media, notifications, shell availability and the native catalog | **Device & tools** |

The home screen shows service status and distinguishes an enabled accessibility service from an active connection and an available window. A running transport can answer health and job queries when interactive work is unavailable.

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
- `--auto-session SERIAL PACKAGE` uses the current foreground if the target is already there. Otherwise it selects a secondary display through paired ADB or the embedded shell. Use `--virtual-session` or `--local-session` for explicit transport selection.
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

On Termux use the native `aapt2` override shown in the [build and device guide](docs/rebirth.md#build-on-poco). Release output is unsigned. The device's signing identity, personal profiles, files, journals, private endpoints, model weights and runtime caches stay outside Git.

## Project history

- [Rebirth implementation and device evidence](docs/rebirth.md)
- [Audit VIII, the original consolidation brief](docs/audits/2026-12-16-Audit-VIII-Consolidation-Rebirth.md) and [evidence archive](docs/audits/README.md)
- [Native commit history before consolidation](LINEAGE.txt), [upstream MIT license](LICENSE.DroidPilot) and [third-party notices](app/src/main/assets/notices/NOTICE.txt)

Audit reports describe the state at the time of each investigation. Branding, product scope and distribution remain owner decisions.
