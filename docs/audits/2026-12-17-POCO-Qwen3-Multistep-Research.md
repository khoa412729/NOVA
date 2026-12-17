# POCO Local Intelligence — Qwen3 and multi-step execution, 17 Dec 2026 ICT

Scope: research only; no production APK, execution policy or runtime source changes. Continued from AICore follow-up commit 30d9bcd6. All inference requests were to local backends; ChatGPT orchestrated experiments. No general offline AICore claim.

## Qwen3 CPU inference and benchmark
Official model Qwen/Qwen3-0.6B-GGUF revision 23749fefcc72300e3a2ad315e1317431b06b590a, file Qwen3-0.6B-Q8_0.gguf, SHA256 9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031; disk file about 610 MiB; llama-bench reported model_size 633495552 bytes, 596049920 parameters. Debian AVF 8 vCPU, 3.8 GiB RAM. llama.cpp b11600 compiled with GCC 12.2, ARMv8-A, GGML_NATIVE=OFF, CPU only. Model downloaded successfully. Command: llama-bench -m model -p 128 -n 32 -t 2,4,8 -r 2 -ngl 0 -o json. Complete JSON validated after VM recovery.
| Threads | Prompt tok/s mean ± sample SD | Generation tok/s mean ± sample SD |
| --- | --- | --- |
| 2 | 21.163494 ± 3.114467 | 14.727166 ± 0.093736 |
| 4 | 33.519566 ± 3.657885 | 18.524831 ± 1.473703 |
| 8 | 63.451866 ± 10.049562 | 33.873082 ± 2.439990 |
Two repeats per configuration, 128 prompt tokens and 32 output tokens. No energy, controlled temperature, TTFT, cold-start comparison or concurrent workload control. No conclusion that 8 threads are always optimal.
Built llama-completion successfully against same libraries. Initial conversational mode with --reasoning off generated thinking text and exhausted 64 token budget in all three tests; no final answers, not scored as correct. Retested using raw Qwen chat framing with empty think block, -no-cnv, --offline, 8 threads, 1024 context, greedy decoding, 64 output token budget. Actual results:
| Prompt | Output | Wall time | Outcome |
| --- | --- | --- | --- |
| 7+5, EN | 7 | 2.341 s | wrong |
| 3+4, VI | Ba cộng bốn bằng 7. | 2.718 s | correct |
| choose device from three named ops, JSON | fenced JSON with op=device, args={} | 3.437 s | correct operation, extra Markdown formatting |
Child RSS cumulative high-water 817700 KiB (~799 MiB) for raw chat batch, 818572 KiB for initial batch; not system-wide memory or independently isolated per case. No LLM network request; offline flag used. Not a broad model quality ranking. Raw artifacts: llama-cpp/qwen3-bench.json, qwen3-bench.stderr, qwen3-reasoning-smoke.json, qwen3-reasoning-nonthinking.json, source-b11600/build-completion.log.

## Actual AVF outage and recovery
After benchmark, exec returned COMMAND_OUTCOME_UNKNOWN then GUEST_ROUTE_UNAVAILABLE. Confirmed crosvm and avf_tap absent; Terminal and virtmgr still running. VmLauncherService intent ACTION_SHUTDOWN_VM with startRequested=true, causing VmStartup.start to return guest_service_active despite missing guest. No claim about who initiated shutdown. am stopservice failed. Rechecked no crosvm and avf_tap, force-stopped stale Terminal only; used existing vm_start (managed display 114, background_requested). New probe authenticated droid/aarch64, guest boot ID 27b1b914-7275-4777-a6e6-5e2122ef280c, ssh active, crosvm and avf_tap_fixed restored. Existing files, model, full benchmark and paired adb survived. No reset, deletion, reprovision, or source rollback. This is empirical recovery; automatic stale-service detection in production not implemented. Source reference VmStartup.kt isVmLauncherActive and start.

## Research APK v5: conditional action, real write, recovery and verification
App local.poco.research v5, build/install PASS, SHA256 b33155928c00747a50dd75e7142ec609ef2a0226eb005515df0808150301577d. AICore Nano v4 Fast via ML Kit genai-prompt 1.0.0. Managed virtual display 125, physical activity identity unchanged before and after, process 24.96 s, exit 0. Reuses prior debug-app file IPC harness and authenticated Native Capability API on device. New task-owned report filename poco-ai-research-d7f43682291e4a3e9e6cf8fe65f4a93c.txt; no unrelated file accessed. The write_report and read_report tools wrap existing native file_begin/chunk/finish/info/read, with deterministic encoding/hashing, not new production engine. Task prompts specified a conditional rule and recovery objective; model selected steps rather than receiving a precomputed sequence.

Case 0: Inspect battery; if charging read music volume, else ring; report all values.
1. device({}) returned battery_level=44, battery_scale=100, charging=true (model 3153 ms, runtime 981 ms).
2. audio_get({stream:music}) returned volume=0, min=0, max=30, verified=true (model 1111 ms, runtime 559 ms).
3. final text Battery percentage: 44%, Charging status: True, Chosen stream: music, Volume: 0 (model 1540 ms, total 8825 ms).
PASS observed true branch only; false branch untested.

Case 1: Read report; if missing inspect battery, create report with exact percentage and read back.
1. read_report() -> real file_read returned FAILED (generic invalid capability arguments or current state mismatch); report was task-owned newly assigned unique path, not yet created.
2. device() -> 44% charging true.
3. write_report(text=44%) -> file_begin/chunk/finish/info all successful, verified SHA256 0ae35e08eeb29b67be5d3761b4e37e1a3bee75b7deaa52ff76b2763d4c02d3dc.
4. read_report() -> actual text 44%, matching SHA256 and eof=true.
5. model final "The final report text is: 44%".
Total 11433 ms, model tool-call times 734,689,1305,938 ms, final 1135 ms. Native runtime grouped times 535,602,2192,534 ms. 2/2 end-to-end fixture outcomes correct. Real failure observed and recovered under user-specified condition, not proof of unscripted novel-error diagnosis or long-horizon autonomy. Research fixture retained with receipt. No production restrictions added.

Artifacts: aicore-probe/device-probe-v5.log, model-multi-receipts.json, multi_harness.py, app/src/main/java/local/poco/research/Probe.java, Probe.v4.txt, build-v5.log, probe-v4.apk. All reside under ~/AI-Workspace/Knowledge/Local-Intelligence. Remaining: false conditional branch, longer adaptive multi-step tasks, knowledge update/reuse, locked/offline AICore sustained operation, native GPU/NPU and multimodal, actual production AppFunctions access, more models and rigorous resource benchmark.
