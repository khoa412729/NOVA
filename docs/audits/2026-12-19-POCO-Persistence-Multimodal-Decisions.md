# POCO Local Intelligence — persistent memory, multimodal perception and Decisions

19 Dec 2026 ICT; native Android normal research APK local.poco.research v14, POCO X8 Pro. Separate research-only package and isolated display. Existing execution engine unchanged. SDKs as previous AICore Agent and Memory report.

## Persistent semantic and episodic memory
- AppSearch research database created by v13; v14 APK update, then two fresh process IDs 21861 and 23711 separated by explicit force-stop of research app only. Both retrieved all 18 real runtime knowledge docs, verified SHA256 provenance and vector dimension 768 for 18/18; no reindex. Query using stored RK12 vector found RK12 first (score 1.0) with same other results and scores; 6 and 14 ms.
- AgentSessionStore implementation stored opaque serialized SDK session in app-private files; initial seed process history=0, model ACK correct in 5763 ms, store wrote 686 bytes, history=2. New process read same 686 bytes, history before=2, correct prior synthetic code POCO-OMEGA-294 in 5870 ms, history after=4 and store wrote 1293 bytes. This is actual cross-process recall, not model weight update or reboot test. No user conversation recorded.
- SDK closes in-memory session; source code and synthetic receipt included. No production store installed.
- This qualifies persisted working/episodic history complementary to semantic RAG. The SDK has optional history compaction but not tested.

## Native multimodal / GUI understanding
- 512x512 synthetic GUI fixture created in app (green Save report lower right, blue Review lower left, red ERROR badge). PNG retained and hashed. Not screenshot of user data or a real app GUI.
- Prompt API explicitly nano-v4-fast and image bitmap. English query asks exact label of bottom-right green button and red status label. Result Save report,ERROR; 5223 ms. Vietnamese query asks green button exact label; Save report; 1230 ms. 2/2. No pixel coordinate grounding or actual native click qualified by this fixture.
- Actual Android virtual displays used; physical activity unchanged at each harness entrance/exit.

## Decisions API retry
v12 download earlier failed with AICore DOWNLOAD_ERROR feature_659. v14 after prior sessions status DOWNLOADING (2), official Java futures callback requested 4503656 bytes, completed after 2.8 seconds, post status AVAILABLE (3); warmup 98 ms. No reset, deletion or permission bypass. Exact root of first failure unknown (retry successful; not proven networking/concurrency cause). Preview stage status UNAVAILABLE (0).
| fixture | expected | actual | probability / confidence | ms |
|---|---|---|---|---:|
| EN charging yes | true | true | p=.97241473 / c=.94482946 | 5437 |
| EN charging no | false | false | p=.0024726233 / c=.9950548 | 197 |
| VI missing file | false | false | p=.028436033 / c=.94312793 | 222 |
| VI exists | true | true | p=.947381 / c=.8947621 | 207 |
| EN unknown state | observe | observe | p=.88244057 / c=.82366085 | 270 |
| EN missing file | write | write | p=.5018868 / c=.25283018 | 244 |
| VI after create | verify | verify | p=.47672713 / c=.21509069 | 244 |

Boolean 4/4; choice 3/3. Warm subsequent requests 197–270 ms (first actual decision 5.437s despite warmup result). Confidence not guaranteed semantic accuracy; 2 correct choices have low confidence and close alternatives. Small authored fixtures; not long-horizon tool correctness, no threshold imposed. No Cloud LLM endpoint used; network state was online for lifecycle.

Sources: https://developers.google.com/ml-kit/genai/agent/android/ ; https://developers.google.com/ml-kit/genai/decision/android ; https://developers.google.com/ml-kit/genai/prompt/android ; https://developer.android.com/reference/android/app/appsearch/AppSearchSession
