# POCO Local Intelligence — system Agent API, EmbeddingGemma, AppSearch

19 Dec 2026 ICT. POCO X8 Pro, Android 16 HyperOS 3, extension levels 24; installed POCO production 5.2.11 (130). Separate non-production local.poco.research APK v9–v12, normal app UID 10324, virtual displays; no production execution-engine change. SDKs ML Kit GenAI Prompt 1.0.0, Decisions 1.0.0-alpha1, Embedding 1.0.0-alpha2, Agent 1.0.0-alpha2. All actual inference from normal research app, not AICore Labs. Internet enabled for model lifecycle; locked/offline behavior has not been qualified.

## Result matrix

| Capability | State | Evidence |
|---|---|---|
| EmbeddingGemma v2 | EXECUTED / TIMED | v9 discovered one model, downloadable, system initiated 343052917 bytes; callback stopped at 147483470; Android job finished; v12 status AVAILABLE (3), warmup and 7 successful vectors. |
| Agent API (Nano v4 Fast) | EXECUTED / TIMED | v12 base model nano-v4-fast, text events partial + complete, two-turn synthetic memory. |
| Decisions stable | DETECTED / DOWNLOAD FAILED | v12 stage 0 status 1, requested 4504001 bytes; progress 2563036; DOWNLOAD_ERROR UNKNOWN, Feature SAPI Kipp, file group feature_659. No decision inference. |
| Decisions preview | NOT AVAILABLE | stage 1 status 0. |
| AppSearch vector | EXECUTED / TIMED | v12 real schema, put 3 docs, six searches, expected stored vectors, scores and threshold filtering. |

## Agent API
- Explicit model preview/FAST, AppFunctions disabled for this no-tool memory test, not a policy for POCO. v10 timed out using a manual continuation and no events (request present in logcat), later v12 uses runBlocking and withTimeout. v10 also erroneously constructed Activities on worker threads for the other branches: those results were prototype failures, not AICore service failures. v12 runs separate static SDK functions.
- turn 0 synthetic code MANGO-731, output ACK, first partial 22334 ms, final 22480 ms, history 2, total 22527 ms.
- turn 1 asks prior code only, partial 4731 ms, final MANGO-731 4734 ms, history 4, total 4743 ms. Successful stateful text session. Not a demonstration of AppFunctions tools, persistent session across restart, or long-horizon reasoning.
- Concurrent embedding and Decisions download; observed wall times not idle inference benchmarks.

## EmbeddingGemma
Model signature embedding_gemma_v2; dimension 768; advertised output dimensions 128/256/512/768; token limit 256; modality IDs [0,1] (text tested; image not tested). Warmup 1292 ms; document embeddings 12476, 5205, 2158, 2816 ms; query embeddings 489, 811, 963 ms. No duplicate weights embedded into APK. System download was actually successful even though v9 callback stalled; do not attribute the stall to network or permissions without evidence.

Four documents: recovery report EN, battery EN, recipe EN, recovery report VI. Cosine similarity of actual 768-dimensional vectors:
| Query | recovery EN | battery | recipe | recovery VI |
|---|---:|---:|---:|---:|
| EN recovery | .88149 | .64308 | .59735 | .78405 |
| VI recovery | .81897 | .59958 | .55209 | .80564 |
| EN charging | .62318 | .80688 | .54425 | .53959 |

Correct topical top-1 3/3 on this small set. VI query also ranked VI recovery second; scores not calibrated confidence. No external inference service was invoked by research code; offline radio-state test still needed.

## AppSearch vector
Separate research database, synthetic 2D vectors. v10/v11 observed all zero scores due to reused mutable array in fixture. v11 match getter also wrong; v12 allocated distinct vectors per document, verified stored vectors, used documented getEmbeddingMatch, correct metrics. No platform vector bug inferred.
- COSINE query [1,0]: recovery [1,0] = 1.0, related [.8,.2] = .97014248, battery [0,1] = 0.0. Lower thresholds -1,.9,.99 returned 3,2,1 results (4,3,3 ms respectively).
- DOT_PRODUCT: 1.0, .80000001, 0.0. Lower -1,.9,.99 returned 3,1,1 results (3,9,4 ms).
- This qualifies normal-app exact vector retrieval in AppSearch, not production corpus scale or ANN performance. Native platform local DB and embedding backend are independently verified; combine next with real runtime knowledge and receipts.

## Sources
- https://developers.google.com/ml-kit/genai/embedding/android
- https://developers.google.com/ml-kit/genai/decision/android
- https://developers.google.com/ml-kit/genai/agent/android/
- https://developer.android.com/reference/android/app/appsearch/AppSearchSession
- https://developer.android.com/reference/android/app/appsearch/SearchSpec.Builder
- https://developer.android.com/reference/android/app/appsearch/SearchResult.MatchInfo
- Raw AAR/POM and APKs preserved on phone under Knowledge/Local-Intelligence; APK SHA256s in evidence. Earlier failed scripts/receipts preserved and distinguished from PASS. V12 separate branches ran concurrently with physical display unchanged at entrance/exit.
