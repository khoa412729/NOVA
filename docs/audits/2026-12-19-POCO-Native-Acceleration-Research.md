# POCO Local Intelligence — native accelerator execution and runtime retest
19 Dec 2026, ICT. Research only; no production runtime/APK edits. Device POCO X8 Pro (2511FPC34G), Android SDK 36, HyperOS; live POCO 5.2.10-poco code 129, source baseline rebirth f8d6260. Previous research commits 91a4955, 30d9bcd, 6b37058 retained. All model inference in this experiment used on-device backend; external assistant orchestrated research, not a claim of independent autonomous operation.

## Reconciliation and AICore conditional/recovery repeat
Native adb and Embedded Shell Binder reported connected; Debian paired ADB server empty after guest restart. Existing runtime/poco_connect.py --connect, run via authenticated exec-android, reconciled the previously paired device and verified identity. No re-pairing, settings changes, reset, or rollback. Prior droidpilot.cjs path had been retired by newer repository commits; harness copy adapted to runtime/poco-android.cjs. AICore research APK v5 remained installed. Wi-Fi validated, physical screen in use; AVF had 8 vCPU, 3927 MiB RAM, 981 MiB swap, 3451 MiB available before tests.

Managed virtual display 143, process exit 0, 22.40 s; physical foreground identity unchanged after release. Nano-v4-fast actual model-selected calls:
- Conditional false branch (not tested 17 Dec): device 35%, charging=false -> audio_get(stream=ring) volume=0/max=15 verified=true -> correct final summary in 7493 ms. True branch already verified 17 Dec. Model calls 4056, 608, 1015 ms including synthesis.
- Missing research report: actual file_read failure -> device 35% -> write_report("35%") using file_begin/chunk/finish/info -> read_report verified text, eof and SHA256 42a5b57352687c45eed8a1802ab9c349d899372065ff340c90d1c137cb9564e6 -> correct final response in 9448 ms. Model calls 482, 566, 685, 612, 2381 ms. Fixture poco-ai-research-5a640e6569e347aeb54909df4552e649.txt retained.
- Harness found one earlier unanswered read-only device request and answered it as well; it is excluded from new task latency/step count. No stale writes observed. Raw logs distinguish the two current cases. Future runs need baseline request enumeration to isolate experiment receipts (not a production guard).
- Local source/receipt: aicore-probe/multi_harness_20261219.py, device-probe-v5-20261219.log, model-multi-20261219-receipts.json; full receipt SHA256 ac511228d7cb79b06093dd4202489d1394a013a1e2cca0cefa0540970d6e3edb. Raw receipt stays on phone; source and model log included below.
- Not tested offline, with screen continuously locked, or in production POCO application. No general long-horizon accuracy estimate.

## Native Android GPU: executed + benchmarked
Shell UID app_process Java + OpenGL ES 3.1 compute shader, EGL offscreen pbuffer. Renderer ARM Mali-G720 MC8, OpenGL ES 3.2. 128x128 FP32 matrix multiply, exact integer-valued inputs; all 16384 outputs matched CPU reference, maximum absolute error 0.0. CPU Java single reference 13.271 ms (not comparable optimized CPU baseline). 1 cold dispatch+glFinish 4.006 ms; 10 subsequent samples 1.030–3.427 ms (median ~1.277 ms). Raw timings in device-gpu.log.

Second independent native GPU API: JNI dlopen of public libOpenCL.so; ARM platform, Mali-G720 MC8 r0p1, OpenCL 3.0. Same matrix, all 16384 outputs correct. First dispatch+clFinish 1.444 ms, next 10 0.801–3.227 ms (median ~0.981 ms). Neither GPU test measures full-model throughput, power or transfer/initialization costs. Both used shell app_process, not ordinary APK process yet. Native Vulkan hardware advertised earlier; actual Vulkan compute not yet tested. AVF Vulkan previously reported llvmpipe; no direct GPU passthrough verified.

## NNAPI explicit accelerator selection: executed + benchmarked
Native JNI bridge dlopen("libneuralnetworks.so"), using public NDK ABI. Compiled locally in AVF using GCC -shared -fPIC -nostdlib, JNI headers and public Bionic libc/libdl exported from device as link stubs. Android app_process shell process. No permissions altered, no root. Four NNAPI devices reported: mtk-dsp_shim, mtk-mdla_shim, mtk-neuron_shim type accelerator=4, nnapi-reference CPU=2; feature level 1000008.
Each supported graph compiled via ANeuralNetworksCompilation_createForDevices with exactly one device. Unlike automatic device selection, this excludes NNAPI reference CPU fallback for the explicitly selected vendor driver. Actual silicon utilization within proprietary vendor driver has not been independently profiled.
 
| Graph | DSP | MDLA | Neuron | Reference CPU |
|---|---|---|---|---|
| FP32 tensor ADD 1x64x64x1 | PASS 4096/4096 ×5 | unsupported | PASS 4096/4096 ×5 | PASS 4096/4096 ×5 |
| FP32 FC 128 -> 64 | unsupported | unsupported | PASS 64/64 ×5 | PASS 64/64 ×5 |
| QUANT8_ASYMM FC 128 -> 64, INT32 bias | unsupported | PASS 64/64 ×5 | PASS 64/64 ×5 | PASS 64/64 ×5 |

| Target/graph | Compile ms | First execution ms | subsequent 4 executions ms |
|---|---:|---:|---|
| DSP ADD FP32 | 34.116 | 7.222 | 0.746–1.327 |
| Neuron ADD FP32 | 62.970 | 3.631 | 1.031–1.369 |
| CPU ADD FP32 | 0.093 | 4.510 | 0.008–0.012 |
| Neuron FC FP32 | 169.707 | 4.836 | 1.331–2.302 |
| CPU FC FP32 | 1.713 | 0.800 | 0.006–0.009 |
| MDLA FC QUANT8 | 36.147 | 2.507 | 0.733–0.826 |
| Neuron FC QUANT8 | 52.273 | 1.860 | 0.763–1.620 |
| CPU FC QUANT8 | 0.352 | 0.373 | 0.006–0.038 |

Execution time includes object creation, input/output registration and synchronous compute; these tiny graphs are dominated by API/driver overhead. CPU reference is faster in warm samples; no inference that accelerators are faster for larger networks. MDLA quantized support is materially different from FP32. No claim that Gemini Nano used that device or that all LLM operators can be compiled. NNAPI is deprecated since Android 15; useful existing research interface, not a production backend decision. Native NeuroPilot SDK direct access not yet verified.

Official reference:
- https://developer.android.com/ndk/reference/group/neural-networks (public symbols, device-specific compilation, operation codes).
- https://developer.android.com/ndk/guides/neuralnetworks (device selection and CPU fallback).
- https://developer.android.com/ndk/guides/neuralnetworks/migration-guide (deprecation).
- https://developers.google.com/ml-kit/genai/prompt/android/function-calling (AICore tool calling).

## Resource observations
At ~02:56 ICT before loop, device battery 35%, discharging, battery service 39.8°C, thermal HAL battery 40.6°C, CPU 57.633°C, GPU/NPU 57.513°C, HAL thermal status 0. Later after AICore, GLES, NNAPI tests, battery 34% (charge counter changed from 2017000 to 1931000 µAh), service temp 41.9°C, current HAL battery 42.3°C, CPU/GPU/NPU 57.94°C. Cached temperatures and immediate HAL samples differ; uncontrolled user/AVF activity. Not an isolated energy-per-inference or thermal throttling benchmark. No hard resource cap set.

## Evidence and next experiments
Local root ~/AI-Workspace/Knowledge/Local-Intelligence. Source and logs included in docs/audits/evidence/2026-12-19-local-intelligence; generated binaries and private full model capability receipts retained on-device. Separate acceleration APK research underway. Need normal app UID validation, native Vulkan compute, native vs guest comparison, larger neural networks with actual per-hardware profiling, sustained offline/locked AICore, multimodal, Xi AI services, memory/experience reuse and wider model/task fixtures. No production integration decision.

## Normal Android application validation — research APK v6
APK build/install PASS, versionCode=6, SHA256 f3192172eed9a91bad0d6400d1e99fbb340c8441b00652bede8ae09407f459a4. Existing v5 source/APK remain in aicore-probe; v6 separate workspace acceleration-apk-20261219. Normal debuggable research application UID 10324, PID 22306; no root or special shell UID. App calls GPU Java APIs and JNI libraries packaged in APK, plus optional uses-native-library declaration for libOpenCL.so. No production application modification. Managed virtual display 144, physical foreground identity unchanged, process exit 0, runtime 5.40 s.
- GLES 3.2 Mali matrix 128x128 correct 16384/16384, first dispatch 3.863 ms, subsequent 0.902–4.081 ms. Java CPU reference 428.245 ms in fresh app, versus 13.271 ms in shell (not comparable optimized CPU benchmark).
- OpenCL 3.0 Mali matrix identical, first 1.762 ms, subsequent 0.693–1.866 ms, all outputs correct.
- NNAPI identical support matrix as shell, all supported graph/device combinations passed 5/5 each; DSP FP32 ADD warm executions 0.689–1.089 ms; Neuron FP32 ADD 1.619–2.426 ms, FP32 FC 1.560–1.885 ms, quant8 FC 0.637–0.800 ms; MDLA quant8 FC 0.789–1.613 ms. Reference CPU warm executions 0.004–0.013 ms depending graph. Compare only like workloads, not device rankings.
- Thus public hardware-facing interfaces are accessible from an ordinary research APK on this phone; not yet from production package com.mobilemcp.pro. NNAPI device targeting rules exclude framework reference fallback, but do not establish physical NPU occupancy or absence of internal driver software paths.
- Local evidence device-accel-v6.log, run_app_accel.py, probe-v6.apk and v6 source snapshot; v7 in progress.

## Vulkan compute — native shell
Debian downloaded/extracted libvulkan-dev 1.3.239, glslang-tools 12.0.0 and spirv-tools 2023.1 into experiment directory without installing globally. GLSL -> SPIR-V compiled and validated. JNI uses Android's public libvulkan; Vulkan 1.3.278, physical device Mali-G720 MC8 integrated GPU type 1, actual compute queue. Allocated host-visible coherent storage buffer, dispatched SPIR-V matrix kernel, host-read barrier, queue wait, compared CPU reference. 16384/16384 exact outputs. Pipeline compile 17.075 ms; first submit/wait 1.417 ms and 10 subsequent 0.542–6.418 ms. Timings are submission-to-idle, not pure GPU execution / large-LLM benchmark. Raw source and device-vulkan.log retained. No guest GPU passthrough inferred.

## Normal APK v7 and direct native vs guest Vulkan comparison
Research APK v7 build/install PASS, SHA256 dd7478b3fa143e5af4e9047e5bbd200452c351a7cbf559b143ae5faadde03cf8. Package local.poco.research normal app UID 10324 PID 25992; display 146, physical foreground identity unchanged, harness exit 0. All v6 checks repeated successfully, plus native Vulkan. Vulkan 1.3.278 Mali-G720 MC8, exact 16384/16384, pipeline compile 14.037 ms, first submit+wait 2.618 ms, subsequent 10 0.572–1.943 ms (median 0.722 ms). GLES and OpenCL and all supported NNAPI combinations again exact. Device-accel-v7.log retained. V6 APK preserved locally; v7 now installed; original v5 project and model-loop APK retained, v7 also retains previous Probe activity (separately launchable). No production updates.
Same GLSL, SPIR-V, buffer size, dispatch workgroups, CPU reference and submission-wait scope compiled as guest Linux executable. Vulkan 1.3.230 llvmpipe LLVM 15.0.6, physicalDeviceType=CPU (4), exact 16384/16384. Pipeline compile 13.531 ms; first submit+wait 165.174 ms; subsequent 10 samples 18.457–30.076 ms (median 23.070 ms). Guest available RAM 3394 MiB, swap used 0. Uncontrolled separate observations, not a rigorously matched thermally controlled comparison. Direct native Android GPU verified, current AVF Vulkan path is software CPU, so native hardware vs AVF software backend distinction is empirically established for this workload.

## Scale-up: 16 batches of 1024-input x 1024-output FC
Shell app_process, 1,048,576 weights, 16,384 outputs, 16,777,216 MACs per execution, FLOAT32 or asymmetric QUANT8 with INT32 biases. 5 runs each targeted supported driver, exact 16384/16384 each. DSP and MDLA FP32 FC unsupported, DSP quant8 FC unsupported. Same support pattern as small graph. Timing includes object and input/output setup and compute.
| Graph/target | Compile ms | First ms | 4 warm ms | Warm median ms |
|---|---:|---:|---|---:|
| FP32 / Neuron | 298.706 | 14.758 | 3.480,3.730,3.826,3.902 | 3.778 |
| FP32 / CPU reference | 0.104 | 4.093 | 2.162,2.292,1.897,1.878 | 2.030 |
| QUANT8 / MDLA | 306.127 | 4.461 | 3.720,1.262,8.894,1.528 | 2.624 |
| QUANT8 / Neuron | 593.648 | 4.181 | 2.866,3.072,5.411,1.209 | 2.969 |
| QUANT8 / CPU reference | 0.086 | 22.269 | 11.866,7.534,7.276,12.515 | 9.700 |
Thus in this small sample, MDLA median execution ~3.7×, Neuron ~3.3× faster than NNAPI CPU reference for this QUANT8 graph, whereas FP32 reference CPU faster. MDLA varied substantially; compile costs excluded from warm comparison. Not proof of model-level speed, optimized CPU comparison, sustained thermal performance or measured hardware occupancy. Raw source NativeProbeFC1024.c and device-nnapi-fc1024.log.

