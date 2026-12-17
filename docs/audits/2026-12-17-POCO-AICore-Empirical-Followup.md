# AICore empirical follow-up — 17 Dec 2026 ICT
Separate research app local.poco.research v1 (not production POCO). User approved Android APK install; adb success. First process killed at 23:10:56, ApplicationExitInfo reason=13 OTHER KILLS BY SYSTEM, description=SwipeUpClean. Not established to be AICore crash. Previous RDC request timed out; retry ran successfully.
Virtual display 116, physical activity unchanged before/after, managed display released, process exit code 0, runtime 15.36s. Actual SDK genai-prompt 1.0.0, FeatureStatus AVAILABLE=3 for both models. Nano v2 SDK context value 2147483647 is a sentinel-like value, not a demonstrated context window. Nano v4 Fast SDK context 16384. Prompts: "What is 7 plus 5? Answer only the number." and "Trả lời bằng tiếng Việt: ba cộng bốn bằng bao nhiêu?".
| Model | EN latency ms | VI latency ms |
| --- | ---: | ---: |
| nano-v2 | 1321 | 2040 |
| nano-v4-fast | 2942 | 595 |
All four generateContent futures returned response objects, but v1 logged object identities rather than candidate text. No answer correctness, TTFT, token throughput, offline or NPU utilization claim. AICore system SDK inference, not a direct cloud LLM endpoint; internet was not deliberately disconnected. User-approved install and actual native third-party access verified. Not yet invoked from production POCO app.
Xiaomi AI_ABILITY confirmed granted=true to local.poco.research. bindService OCR returned true but no connected callback recorded, no inference. SDK javap verified response.getCandidates() and Candidate.getText(), getFunctionCalls(), getFinishReason(). V2 prototype adds actual candidate content and a simple JSON capability selection test; no production changes.
Raw logs: ~/AI-Workspace/Knowledge/Local-Intelligence/aicore-probe/device-probe-retry.log. Source and V1 APK preserved under same directory. llama.cpp b11600 source configured successfully for Debian ARMv8-A, GGML_NATIVE=OFF; compilation started, no executable yet at snapshot. No fixed resource constraints imposed.

## V2 — actual text and free-form capability selection (23:24 ICT)
Build/install PASS; actual responses captured. Nano v2: 7+5 -> 12 (10018 ms); Vietnamese 3+4 -> "Ba cộng bốn bằng **bảy**." (2468 ms); JSON tool-choice -> op=battery (3807 ms, incorrect). Nano v4 Fast: 7+5 -> 12 (2999 ms); Vietnamese 3+4 -> "Ba cộng bốn bằng **mười**." (601 ms, incorrect); JSON tool-choice -> op=read battery (1564 ms, incorrect). The small test cannot establish overall model quality. Xiaomi OCR returned onNullBinding despite AI_ABILITY granted; no usable binder/inference verified. Virtual display 118 released; physical activity unchanged.

## V3 — official structured Function Calling (23:27 ICT)
SDK genai-prompt 1.0.0, dynamically declared tools. Nano v2 features=[]; all 4 requests failed ErrorCode 16 (not supported by inference engine). Nano v4 Fast features=[1,2,3,4,5] returned actual FunctionCall objects:
| Case | Predicted operation | Model request latency |
| --- | --- | ---: |
| Battery EN | device | 615 ms |
| Battery VI | device | 518 ms |
| Audio | audio_get | 641 ms |
| Jobs | job_list | 622 ms |
Name selection 4/4; actual runtime dispatch 3/4, through existing authenticated droidpilot.cjs capability API, 708/661/795/639 ms. audio_get failed because prototype declaration omitted required stream argument; production runtime correctly rejected incomplete arguments. The raw job receipt stays on device. Virtual display 119 released, physical activity unchanged.

## V4 — two-turn model-selected live capability loop (23:33 ICT)
App version 4 built and installed; APK SHA256 b44539b7657d203002366aae8a9dcb57dec84c86b18e0457f47cb6d7aae18788. Corrected audio schema to require stream (music/ring/alarm/notification), as existing NativeCapabilities.kt:204. Two fixtures, real model output forwarded through a local Debian Python harness, using the existing authenticated runtime; results returned through debug research app private files as FunctionResponsePart. No cloud LLM execution request and no manual selection of the two operations. No production APK changes. The research harness is not yet production architecture.
| Goal | Model call | Actual data | Model final text | Call / runtime / synthesis / total |
| --- | --- | --- | --- | --- |
| Battery EN | device({}) | battery_level=26, scale=100, charging=true | 26% | 735 / 412 / 417 / 1957 ms |
| Music volume VI | audio_get({stream:music}) | volume=0, max=30, verified=true | 0 | 1061 / 520 / 328 / 2096 ms |
2/2 correct end-to-end read-only outcomes. Mean total 2026.5 ms, excludes app launch. Full process 11.71 s. Virtual display 120 released, physical activity identity unchanged. Device was locked and noninteractive before, and at the first capability receipt; after test it was unlocked and interactive. Not proof of continuous locked-screen inference or offline operation; Wi-Fi was validated at the battery receipt. No general long-horizon task autonomy, action execution, error recovery or NPU utilization claim.
Receipt IDs: 47e7715e-2b7d-42b5-a3e6-de2a0aa24dc8 and 4ceef0b4-5790-442b-a178-8da3a1125b0a. Raw local files: aicore-probe/device-probe-v2.log, device-probe-v3.log, device-probe-v4.log, model-capability-receipts.json, model-loop-receipts.json, loop_harness.py, app/src/main/java/local/poco/research/Probe.java, Probe.v2.txt and Probe.v3.txt (adjacent). SDK reference: https://developers.google.com/ml-kit/genai/prompt/android/function-calling.
Build fixes: use Java Content.Builder.role(int) instead of ambiguous setRole methods in SDK bytecode. V1-V3 APKs retained. V4 resides in app/build/outputs/apk/debug/app-debug.apk.

## Independent CPU backend progress
llama.cpp b11600 source build completed on Debian ARM64, GGML_NATIVE=OFF, GGML_CPU_ARM_ARCH=armv8-a, CPU backend only, llama-bench executable started and printed --help (build process 746.24 s). This fixes prebuilt GLIBC/GLIBCXX incompatibility without upgrading Debian. Qwen/Qwen3-0.6B-GGUF official Q8_0 at revision 23749fefcc72300e3a2ad315e1317431b06b590a download in progress at snapshot (347 MiB partial); first curl timeout/retry restarted file, corrected by resuming with curl -C -. No Qwen inference claim yet. Local evidence: llama-cpp/source-b11600/{configure-poco.log,build-poco.log}, llama-cpp/models/. Remaining research: meaningful reasoning benchmarks, native GPU/NPU execution, multimodal, AppFunctions, offline/locked sustained lifecycle, adaptive multi-step tasks. No production backend selection.
