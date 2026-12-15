# Project Nova — Audit III: Backend Intelligence & Cross-runtime Integration

Date: 2026-12-15 (ICT). Baseline: Nova 5.1.45-nova, protocol 2, versionCode 105; native source HEAD 64bf001 (5.1.44). Scope: source inspection and targeted live checks on POCO. No source, APK, Android permission or foreground changes; embedded shell was started in background by its built-in probe.

## 1. ACC mobile: confirmed incompatible health contract

acc_mobile.py selftest: 7/7 PASS (synthetic, protocol 1 and -local fixtures). Live health dispatch using SQLite :memory: returned ERROR, Health verification failed, 545 ms. Current Nova core returns protocol 2 and -nova version. The adapter explicitly requires protocol 1 and a -local suffix. This is a confirmed false negative at the adapter, not evidence of a broken APK. Its action allowlist contains health, focus-self, probe-self, prepare-self, draft-test; the latter legacy paths also require migration assessment (Audit II). No production receipt written, no message sent. ACC service-wide status was not tested.

## 2. Embedded shell: on-demand availability verified

Before probe: native ADB connected, embedded_shell_status connected=false. Built-in embedded_shell_probe took 1035 ms and returned connected=true, server_uid=2000, protocol=2, system_service_alive=true, stdin_roundtrip_verified=true, child_exit_code=0, process_initial_alive=true, process_terminated=true, outcome_verified=true. Foreground package unchanged. Subsequent local_virtual_backend.available() returned true and embedded_shell_status remained connected.

EmbeddedShell.spawn() calls start(); start bootstraps via WirelessAdb and attaches the Binder service. Idle disconnected is not equivalent to unavailable. Earlier audits observed genuine disconnection but did not establish failure. The probe starts a background service and temporary processes; this is not a read-only status query. Full PTY and virtual display execution were not tested here.

## 3. Backend selection and installer semantics

One external ADB device connected. Live choose_backend for the current foreground target selected physical; for another target selected virtual (preserve_physical_foreground), using the available external ADB route. No app launched. Local embedded shell availability verified separately. choose_backend checks physical foreground, then external ADB, then embedded-local fallback. The fallback under actual external ADB loss was not tested. Selection is currently scoped to virtual session entrypoints, not a universal capability router.

Installer connection status: installer_backend=stock, adb_installer_available=true, embedded_installer_available=true, privileged_installer_implemented=true, shizuku_manager_installed=false, external_shizuku_required=false, legacy_shizuku_backend_alias=embedded. NativeCapabilities routes apk_install_shizuku and apk_install_embedded to EmbeddedInstaller, apk_install_adb to AdbPackageInstaller. Old Shizuku names do not prove an external Shizuku dependency. No installation performed in this audit.

## 4. OCR and local computing

Termux binaries present: node, python, adb, ffmpeg, tesseract, llama-cli. Default Tesseract language listing only shows eng, but native_vision.py uses its explicit native-tessdata directory; eng.traineddata and vie.traineddata are present. Actual fixture vision-fixture.jpg (111060 bytes) runs:
| Language | Result | Words | Time |
|---|---|---:|---:|
| eng | PASS | 16 | 935 ms |
| vie | PASS | 19 | 788 ms |
| eng+vie | PASS | 17 | 1261 ms |

PASS means execution returned OCR words; accuracy was not measured. Foreground unchanged. Native image_ocr uses bundled ML Kit Latin (source verified); it was not benchmarked against this fixture. Native catalog advertises Termux fallback, but automatic fallback behavior was not proven. Preserve language coverage when evaluating consolidation. Local model and llama-cli exist; inference not rerun.

## 5. Discovery gap

Live native catalog: 69 operations, tree_granted=false, notification access and connection true, local_ai=no_model_installed, OCR=bundled_mlkit_latin_with_termux_fallback. Python unified_runtime.catalog(): 34 typed gateway operations; native job action kinds: 4. These are different abstraction layers and must not be added to claim a total unique capability count. The unified catalog still advertises local transport as Shizuku/RISH despite local_virtual_backend.py using embedded shell terminal. The native catalog does not describe the Termux local model. Availability, implementation, contract and successful outcome are distinct.

## 6. Consolidation implications (not product decisions)

- ACC adapter is a concrete compatibility repair candidate; modernize version/protocol negotiation and test actual production health, not only stale synthetic fixtures.
- Capability discovery should reflect existing implementations and their live availability, including lazy backends, rather than equate idle state with failure.
- Evaluate backend routing by desired outcome, language, privilege and foreground preservation. Do not remove proven fallback paths solely because a new native path exists.
- Reconcile catalog claims and obsolete aliases with actual consumers. Reuse working components; no requirement to build another middleware layer.
- The product identity remains user-led. No code changes or new runtime constraints made.

## Evidence and remaining scope

Source paths: ~/AI-Workspace/Sandbox/DroidPilot-Nova-5.1.1-separation/app/src/main/kotlin/com/mobilemcp/pro/service/{EmbeddedShell,NativeCapabilities,InstallerConnection}.kt; com/mobilemcp/pro/NativePackageInstall.kt; ~/AI-Workspace/Runtime/POCO-Agent/{acc_mobile,workflow,unified_runtime,virtual_backend,local_virtual_backend,native_vision,local_ai}.py. Live RDC output from 2026-12-15 Audit III.

Remaining: real virtual-display E2E and fallback on transport loss, full PTY, native OCR accuracy comparison, local inference, current consumer usage including ACC orchestration, license/release reproducibility and product definition. Full-system audit remains partial. See Audit I and II for prior evidence.
