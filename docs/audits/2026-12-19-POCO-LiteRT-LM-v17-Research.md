# POCO Local Intelligence — LiteRT-LM v17: no-network-entitlement and NPU-path probe

Date: 2026-12-19, Asia/Ho_Chi_Minh. Research only, no production runtime changes.
Parent: [v16 native CPU/GPU study](2026-12-19-POCO-LiteRT-LM-Native-Research.md), [master evidence map](2026-12-19-POCO-Local-Intelligence-Evidence-Map.md).

## Provenance
- Device: POCO X8 Pro MT6899. Research package local.poco.research versionCode 17 / versionName 17; APK SHA-256 a287675b17626f8908cbc7abf8fe404cbf440f1b859b9c7c540390699cde24b5.
- Same Qwen3-0.6B INT4 LiteRTLM model as v16, bytes 343490560, SHA-256 bf1aba9ce8d963124407353c6aa4cbf72eba78db21ae133de983eac672ce83e0. C API 1.2.0. Kept exact prompt fixtures, 1024 token configured context and 80 output token cap are test parameters only.
- Manifest removed INTERNET solely in the research build using tools:node=remove; runtime check returned -1 in two distinct processes. The device itself remained connected. This establishes local inference without app network entitlement; it is not a device-wide offline or AICore offline test.
- Raw evidence extracted from Android logcat through existing Embedded Shell Binder / native poco-terminal.cjs (shell UID 2000), not via Debian. Guest SSH protocol failure did not block this native operation. Source/build/harness retained under ~/AI-Workspace/Knowledge/Local-Intelligence/acceleration-apk-20261219; research branch remote receipts updated separately, device clone not confirmed synced.

## CPU/GPU (PID 14804)
All six generations completed 08:05:27–08:05:40, status 0. GPU correctness 3/3, CPU 2/3 (Vietnamese answer wrong), on only three fixtures.
| Backend | Init ms | P0 TTFT ms | P1 TTFT ms | P2 TTFT ms | P0/1/2 prefill tok/s | P0/1/2 decode tok/s |
|---|---:|---:|---:|---:|---|---|
| CPU | 2085.853 | 901.830 | 970.087 | 869.241 | 32.961 / 31.663 / 30.726 | 45.464 / 44.235 / 43.373 |
| GPU | 2812.306 | 470.955 | 270.885 | 309.796 | 105.813 / 121.124 / 91.138 | 5.079 / 43.094 / 40.794 |

v16 first native init times 3602.558/7096.907 ms vs v17 2085.853/2812.306 ms after prior run and APK update; cache/thermal state not controlled, so this is not a controlled warm/cold benchmark. Backend selection logs plus v16 full OpenCL delegation show GPU execution feasible. Physical state Dozing observed after tests; v17 continuous wakefulness trace unavailable due guest transport; no claim of uninterrupted lock/Doze. No energy or sustained thermal measurement.

## NPU request (PID 32232)
- Launched existing research activity on virtual display 161 through native terminal at 08:10:43; selected backend npu and supplied APK native libdir.
- Initial NpuAccelerator registered, but explicitly missing TF_LITE_AUX in this generic model. Runtime chose generic compiler-plugin path; logged XNNPACK partitions for prefill/decode; second environment reported kLiteRtStatusErrorNotFound for NPU. No verified NPU partition or NPU hardware utilization for the LLM. The successful v15 two-op NPU graph remains distinct.
- Init 4563.099ms, P0 42 (TTFT 5339.202ms, prefill 6.291 tok/s, decode 1.371 tok/s), P1 incorrect Vietnamese (TTFT 2862.066ms, prefill 10.918 tok/s, decode 8.755 tok/s). At capture no P2/DONE receipt. Incomplete run; these are requested-backend/fallback numbers, NOT NPU performance. CPU-only num_threads setting also logged invalid for NpuConfig, a research harness defect. Virtual display lifecycle/third-generation completion not proven.
- Model metadata from Debian official ModelInfo: LLM, max_context_tokens 4096, text CPU/GPU, NPU brand UNKNOWN and soc null; supports_thinking=false, supports_function_calling=false and no vision/audio/video. A model-specific MediaTek packing/compilation route compatible with MT6899 remains open. Do not substitute MT6993 model without compatibility verification.
- Classification: requested NPU execution produced text; actual NPU LLM hardware execution NOT established. Native CPU/GPU app no-INTERNET generation executed and benchmarked. Direct shell collection independently executed.

## Evidence
- [Native v17 logcat and package state](evidence/2026-12-19-litertlm-v17/native-logcat.txt)
- [NPU registration and dispatch log excerpt](evidence/2026-12-19-litertlm-v17/npu-dispatch.txt)
- Prior v15/v16 receipts and sources remain intact. No production integration, changes to device connectivity or artificial execution restrictions.
