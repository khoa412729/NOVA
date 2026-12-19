# POCO Local Intelligence — Debian CPU custom model comparison

19 Dec 2026 ICT; POCO X8 Pro / Dimensity 8500-Ultra / Android 16 / Debian ARM64 AVF. Research only, no product runtime or production changes.

## Evidence and method
- llama.cpp source b11600, locally built ARM64 CPU backend; no GPU layers. GGUF downloaded from Hugging Face; all generation command invocations use --offline. This is local inference, not a proven global airplane-mode test.
- Qwen3-0.6B-Q8_0.gguf: 639,446,688 bytes. Qwen3-1.7B-Q4_K_M.gguf: 1,282,439,264 bytes; ggml-org/Qwen3-1.7B-GGUF revision daeb8e2d528a760970442092f6bf1e55c3b659eb, SHA256 d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5 verified on phone.
- Benchmark: llama-bench -p 128 -n 32 -t 2,4,8 -r 2 -ngl 0 -o json. Different quantizations, run times and uncontrolled system/thermal load; not an equal-conditions architecture comparison. Raw benchmark JSON includes timings and memory model size. Peak RSS, energy, actual CPU/GPU frequency not collected for these runs.
- 0.6B reference benchmark was collected earlier; 1.7B measured this session. AICore/Gradle builds and other workloads coexisted during quality runs: wall times are descriptive only.

| Threads | 0.6B prefill t/s | 0.6B gen t/s | 1.7B prefill t/s | 1.7B gen t/s |
|---:|---:|---:|---:|---:|
| 2 | 21.16 | 14.73 | 5.92 | 4.33 |
| 4 | 33.52 | 18.52 | 11.35 | 6.53 |
| 8 | 63.45 | 33.87 | 24.55 | 8.35 |

## Exact-output fixtures
Seven hand-authored EN/VI cases, greedy temp=0, manually formatted Qwen non-thinking chat prompt; context 1024, max generation 64, 8 threads. Not a standardized general model benchmark and not a substitute for testing thinking/chat template variants.

| Fixture | 0.6B | 1.7B |
|---|---|---|
| EN arithmetic | wrong 7 | correct 12 |
| VI arithmetic | wrong 14 | correct semantic answer 7, violates numeric-only format |
| EN choose tool | correct create_file | correct create_file |
| VI choose tool | wrong observe | wrong execute |
| EN action order | wrong create,verify,observe | wrong create,verify,observe |
| VI prerequisite logic | wrong CÓ | semantically correct KHÔNG, extra punctuation |
| Plain JSON | correct fields wrapped in Markdown, invalid raw JSON | same |

Exact fixture pass 1/7 vs 2/7 (strict case/whitespace-normalized string; JSON parsed); descriptive semantic accuracy higher for 1.7B. The order prompt assumes observation before action; ambiguity is recorded in evidence, not a universal capability score.

## Structured output experiment
Same models with llama.cpp JSON schema restricting object fields and four allowed tool strings. English missing-file and Vietnamese after-action verification fixtures. Both 2/2 valid JSON, 0.6B 1/2 correct, 1.7B 2/2 correct. No evidence of guaranteed semantic selection. Schema test prompt differs from plain test; not a controlled causal assessment of grammar impact. Actual outputs and timings preserved.

## Findings
- Both backends/model configurations have been executed and benchmarked. 1.7B accepts structured output constraints and performs better on these small fixtures, but failed plain tool-selection/ordering. Unqualified autonomous use is not established. Deterministic POCO runtime can invoke and verify capabilities independently; no execution policy or production integration changed.
- CPU-only local fallback is viable. Native Android Mali/NNAPI acceleration results in separate evidence do not imply llama.cpp GPU/NPU acceleration. Benchmark native backends and alternative models independently.
- Next contexts not yet empirically qualified: cold/warm server reuse, TTFT, peak RSS under multiple workloads, multi-turn agent recovery, user display/lock/network state, long-context and high-load energy/thermal behavior.
- Source: https://github.com/ggml-org/llama.cpp ; https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF/tree/daeb8e2d528a760970442092f6bf1e55c3b659eb ; https://huggingface.co/Qwen/Qwen3-0.6B

Evidence: evidence/2026-12-19-qwen-comparison. Full original CLI logs and model weights preserved in device Knowledge/Local-Intelligence/llama-cpp; repo stores structured receipts, scripts, and filtered perf logs. No model weights committed.
