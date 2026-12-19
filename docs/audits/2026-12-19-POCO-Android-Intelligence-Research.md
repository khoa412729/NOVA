# POCO Local Intelligence — Android system / Xiaomi AI accessibility
19 Dec 2026 ICT. Research only, no changes to POCO production source or app. Experiment baseline rebirth a38b3d4; POCO AI Research v8 (local.poco.research), SHA256 a434c09fd0e1d34c111891744b1df0b6ab04538b1d50aed3f29d1f1569551fc6, ordinary app UID 10324, Android SDK 36. Installed successfully. Managed virtual display 148, physical foreground unchanged before/after, harness exit 0. SDK34-ext12 build; public Android 16 manager objects queried by service name; no Android security settings changed. Previous v5-v7 APKs/source preserved; v8 retains activities for prior research.

## Xiaomi inventory and actual binding
APK manifests extracted from installed packages using adb pull and aapt2 xmltree, locally retained with package dumps, never committed vendor APKs. Service summaries extracted (name, manifest permission, export, enabled, actions). Package versions/details in local dumpsys. API access test used exact manifest action and explicit component, BIND_AUTO_CREATE, ordinary app, sequential bindings, no model or data requests. All binding connections released. Results:
- com.xiaomi.aiservice AI_ABILITY protection=0x0 normal; granted to ordinary research app. 15/15 selected exported services bindService returned true, followed by NULL_BINDING in 9.6–180.5 ms: OCR, OCR Exp, NER, BERT, CLIP, SigLIP, NLU, NLU Intent, ASR, Translation, Summary, AI Search, Segmentation, Similarity Clustering, AICoreService. Prior OCR no-action null result now replicated with correct action. Not proof of model absence or permanent incompatibility. Exact null-binding cause not established; generic RENDER_TURBO whitelist log relates to rendering and was not interpreted as AI authorization.
- com.xiaomi.aicr AiCrCoreService (AICR_ENGINE): bind true, connected and live Binder, descriptor empty. Vendor log from UID 10155 explicitly states onTransact denied for UID 10324 after descriptor query. Binding alone does not confer operational access.
- AiCrCognitionService (AICR_CONGNITION_ENGINE, vendor spelling): connected with alive descriptor com.xiaomi.aicr.IAiCrCoreService (9.9 ms). No method invocation, authorization or inference validated; needs documented SDK/protocol rather than guessing private transaction IDs.
- LLMService: runtime PackageManager permission com.xiaomi.aicr.permission.OPEN_CAPABILITY_INTERFACE = 0x12 signature|privileged, not granted; binding not attempted. Manifest showed legacy 0x03; runtime effective permission authoritative.
- com.xiaomi.aiasst.vision offline TranslateService: bind true, NULL_BINDING 237.6 ms. TranslateSdkService: xiaomi.permission.aivision.MI_AI_TRANSLATE effective 0x12 signature|privileged, not granted; binding not attempted.
- No inference from any Xiaomi AI service demonstrated, no privilege bypass, no personal data queried. Model lifecycle and cloud/local inference remain unverified.

## Android Intelligence APIs — actual results
Ordinary app getSystemService returned AppFunctionManager, AppSearchManager, OnDeviceIntelligenceManager and TextClassificationManager. Availability is not an inference claim.
- TextClassifier executes synthetic email selection research@example.test; entity=email, confidence=1.0, 2 offered actions, 110.598 ms. No action executed. Offline not deliberately tested.
- SpeechRecognizer recognition available=true and on-device recognition available=true; no recognition or microphone recording attempted. Availability only.
- TextToSpeech default engine=com.google.android.tts. 28 English/6 Vietnamese advertised voices not requiring network. SynthesizeToFile using en-AU-language (1833.4 ms, 145186 bytes) and vi-VN-language (185.6 ms, 145868 bytes), results SUCCESS. Verified actual WAV files by cache readback, mono 24kHz 16-bit PCM, durations 3.02379 and 3.038 s, SHA256 in tts-wave-evidence.json. Network remained available; this is not independently measured offline operation or proof of linguistic quality. Synthetic phrases only; no audio played on physical device.

## AppFunctions
Native Binder app_function and service manager class present. Shell query-services found 17 declarations (Settings, Google Photos, Wellbeing, GMS, Xiaomi Gallery, AICR, Clock, Weather, Calendar and others). dumpsys app_function yielded 109 indexed AppFunctionMetadata entries, not necessarily all distinct functions or enabled; IDs only retained, no private content. cmd app_function help reports no shell command implementation on this build.
EXECUTE_APP_FUNCTIONS requested by v8 but effective protection=0x14 (internal|privileged), checkSelfPermission=false. DISCOVER_APP_FUNCTIONS and EXECUTE_APP_FUNCTIONS_SYSTEM not registered/visible to this APK. Existing native production POCO package dump did not list EXECUTE_APP_FUNCTIONS/DISCOVER. Cross-app calls not tested without permission; ordinary POCO app cannot assume access to system/third-party AppFunctions. Own app functions are a separate use case. No bypass; official documentation states authorized callers need EXECUTE_APP_FUNCTIONS or system equivalent. AppFunction discovery metadata is an inventory, not an execution receipt.

Sources:
https://developer.android.com/ai/appfunctions
https://developer.android.com/reference/android/app/appfunctions/AppFunctionManager
https://developer.android.com/reference/android/speech/SpeechRecognizer
https://developer.android.com/reference/android/speech/tts/TextToSpeech

## Research artifacts
Local ~/AI-Workspace/Knowledge/Local-Intelligence/hyperai-20261219 and acceleration-apk-20261219. Raw manifest dumps/vendor APKs and filtered logs retained locally. Commit includes structured service inventories, AppFunctions registry counts/IDs, selected Core authorization receipt, actual v8 app log, research source, manifest, harness, TTS file metadata. No proprietary APK or full system log included. Model acquisition Qwen3-1.7B-Q4_K_M completed on AVF at ggml-org revision daeb8e2d528a760970442092f6bf1e55c3b659eb; benchmark in progress separately. Production live device subsequently advanced to 5.2.11-poco code130 by its existing workflow, not changed by this research.

