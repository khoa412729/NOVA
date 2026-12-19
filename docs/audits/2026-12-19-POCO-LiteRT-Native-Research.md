# POCO Local Intelligence — LiteRT native accelerator research (2026-12-19)

## Baseline and scope
POCO X8 Pro, MT6899 / Dimensity 8500-Ultra, Android 16/HyperOS 3; ordinary debuggable research app local.poco.research version 15; production unchanged. Debian AVF active. Research only; no production adoption decision. APK sha256 ab08f09d30c297247fe20f094b373f05f5289f8ceda16c4c618bf4d79fa05ea4.

## Dependencies / fixture
- Google Maven `com.google.ai.edge.litert:litert:2.5.0`, `litert-gpu:2.5.0`, `litert-npu-runtime-mediatek:2.5.0`. Official docs: https://ai.google.dev/edge/litert/next/mediatek ; https://ai.google.dev/edge/litert/next/android. MT6899 not explicitly listed in the consulted support table; direct empirical evidence below.
- Fixture TensorFlow v2.20.0 add.bin, shape [1,8,8,3], two ADD operations, output 3*x. SHA256 038f8d317c07b094e3b7d0c7aba60a3d9e441eb4188c8515920108b963c3873d; exact fixture included, source https://github.com/tensorflow/tensorflow/tree/v2.20.0/tensorflow/lite/testdata.
- LiteRT Environment returns [NPU,GPU,CPU]. Explicit accelerator per CompiledModel.Options, one input/output, float32 192 values, 8 measured calls per backend. Timings include model.run and output read, exclude input write. Median of runs 1–7; run 0 first inference.

| Selected backend | Env ms | Compile ms | First ms | Warm median ms | Exact outputs |
|---|---:|---:|---:|---:|---:|
| CPU | 12.177 | 8.351 | 0.131 | 0.021538 | 8/8 |
| GPU | 1.304 | 330.901 | 1.766 | 1.88777 | 8/8 |
| NPU | 1.158 | 272.437 | 2.123 | 0.453846 | 8/8 |

All max absolute errors 0.0. CPU XNNPACK replaced 2/2 nodes; GPU LITERT_CL replaced 2/2 nodes, OpenCL device created. MediaTek compiler selected 2/2 ops, one partition, JIT reserialized, loaded libLiteRtDispatch_MediaTek.so, NeuronAdapter libneuronusdk_adapter.mtk.so and SDK 8.2.26, compiled bytecode and runtime version matched. DispatchDelegate replaced whole compiled partition. AIDL Neuron client v5 connected despite unsuccessful older HIDL path and SELinux denial of direct INeuronService. No permission relaxation. This is successful vendor delegate execution rather than merely availability, not physical NPU silicon counters. For this tiny graph CPU is fastest; accelerator overhead dominates. LLM entire graph not yet established by this fixture.

## Virtual display observations
Two attempts with ManagedSurfaceSession failed before launching the activity at "Cannot associate new virtual surface" (SurfaceFlinger association). Headless benchmark reused existing secondary_display lifecycle, targeted logical display 158, independently verified top resumed research activity on that display, physical resumed package unchanged before/after. No production code change. Display screenshot not needed for numerical probe. Exact harness source included. Cold activity launch 787 ms separate from model compilation.

## Evidence
`evidence/2026-12-19-litert-native/` contains Java source, fixture, Gradle config, startup failure and successful harness logs, native partition/dispatch excerpt, hashes. Full PID-scoped native log retained in device Debian research directory `~/AI-Workspace/Knowledge/Local-Intelligence/acceleration-apk-20261219/device-litert-v15-native.log`.
Additional model investigation: public Qwen3-0.6B dynamic INT4 LiteRT-LM model downloaded, 343490560 bytes, SHA256 bf1aba9ce8d963124407353c6aa4cbf72eba78db21ae133de983eac672ce83e0, revision 8d42ab5f1db14cad987fac57aeb17d070f9e180d, https://huggingface.co/litert-community/Qwen3-0.6B. NOT the same weights/container as previous GGUF benchmark; no equivalence asserted. Gemma 3 270M requested authorized weight access (HTTP 401); not bypassed. Native LiteRT-LM execution is a separate experiment.

