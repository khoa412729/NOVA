# Project Nova — Audit V: Source Consolidation, Dependency Provenance & Build Architecture

Date: 2026-12-15 (ICT). Scope: source, build artifacts, local toolchain, dependency provenance, signature and binary identity. No source changes, new build, install, permission changes or UI actions. Historical logs are not new build results.

## 1. Production identity: verified

Installed com.mobilemcp.pro versionName 5.1.45-nova, versionCode 105, minSdk 30, targetSdk 34. Installed base.apk, workspace app/build/outputs/apk/release/DroidPilot-Nova-5.1.45-arm64-r8.apk and /sdcard/Download/DroidPilot-Nova-5.1.45-arm64-r8.apk share SHA-256 a1ff5d81a79de1d502b6a528a173d87f57b5e6005fc0aed02a174a6c2cab99f0. apksigner verify --verbose: Verifies, APK signature scheme v3 true, one signer; v1/v2/v3.1/v4 false. Signing identity trust and key continuity were not independently established; no private keys inspected.

Active source ~/AI-Workspace/Sandbox/DroidPilot-Nova-5.1.1-separation: HEAD 64bf001 (5.1.44), 11 local commits beginning 24a700a (5.1.34), 103 tracked paths, no remote. Dirty AGENTS.md, app/build.gradle.kts, app/proguard-rules.pro; untracked client/ocr-smoke.cjs, docs/, droidpilot-candidate.cjs, separation-audit.json, separation-stage2-audit.json, verification/. GitHub NOVA stores audit documentation, not the production source. Exact installed binary is verified; no complete release commit or reproducible build proof yet.

## 2. Artifact inspection

| Artifact | Bytes | DEX count | Library ABIs |
|---|---:|---:|---|
| ARM64 debug | 38056683 | 8 | arm64-v8a |
| Universal debug | 74203332 | 8 | arm64-v8a, armeabi-v7a, x86, x86_64 |
| ARM64 R8 signed release (installed) | 20528379 | 1 | arm64-v8a |

R8 signed release is 46.1% smaller than ARM64 debug, 72.3% smaller than universal debug; comparisons mix build types and ABI count. Native libraries occupy 13,196,328 compressed bytes in ARM64 release, classes.dex 3,130,380, assets 1,284,760, org 1,240,455, resources.arsc 1,118,520. All three APKs contain only assets/terminal/pty-host-arm64-v8a. EmbeddedShellMain.extractPtyHost iterates Build.SUPPORTED_ABIS and throws UnsupportedOperationException("No PTY host for device ABI") if absent. Universal library packaging does not ensure universal PTY functionality. No non-ARM64 runtime test.

## 3. Build architecture and portability

Gradle wrapper 8.5 with distribution SHA256 pinned; AGP 8.2.2; Kotlin 1.9.22; Java 17; compileSdk 34 extension 12. POCO OpenJDK 17.0.21.1; local SDK build-tools 34.0.0 and android-34-ext12; Gradle cache in POCO-Agent/gradle-home. local.properties (ignored) supplies sdk.dir. Test JUnit and Hamcrest sourced from Gradle installation lib directory. Six binary adb dependency files bundled directly. ML Kit text-recognition 16.0.1 and AndroidX/Material/WebSocket/Gson/coroutines versions explicitly declared. No dependency lockfile or verification metadata identified in tracked file listing.

Debug assemble exports APK unconditionally to /sdcard/Download; deployBackground depends on assembleDebug and calls deploy-background.sh; verifyBackground uses --check. Release minification enabled; signing not configured in shown build.gradle.kts. Signed artifact exists separately from app-release-unsigned.apk. PTY C source tracked alongside prebuilt ARM64 helper; no build task/script for compiling that helper found by source search. Build workflow assumes POCO layout in some tasks; portability to normal desktop/CI not demonstrated.

Historical logs: droidpilot-optimization-5145-r8.log failed at minifyReleaseWithR8 (20s); droidpilot-optimization-5145-r8-fix.log BUILD SUCCESSFUL (1m23s), unit test task UP-TO-DATE, not a fresh test run. No clean rebuild performed this audit. app/build 410M, .gradle 7.3M, gradle-home 1.2G (local disk usage, not distributed app size).

## 4. Dependencies and provenance

Tracked adb binaries: libadb-android 3.1.1, spake2-android 2.2.1, Conscrypt Android 2.5.3, Bouncy Castle bcprov/bcpkix/bcutil 1.81; directory ~13M. Four Shizuku 13.1.5 AARs and four POMs in vendor-maven (~122K). No Rikka Shizuku import/dependency declaration found in current source/Gradle search; only repository declaration remains in settings.gradle.kts. This is a likely stale build dependency, not proof that all Shizuku-inspired functionality should be removed. EmbeddedShellMain explicitly attributes Binder delivery pattern to Shizuku (Apache-2.0). ApplicationLifecycle uses Obtainium community data endpoint; code-copy vs independent implementation not yet established.

Reference provenance observed: DroidPilot 73e5b3f, MIT (upstream); Shizuku-harvest b844bc4, Apache-2.0; Obtainium-Harvest-Reference/LICENSE.txt GPLv3; focus-harvest/scrcpy-v5.1/LICENSE Apache-2.0; Tasker-MCP e45e576, upstream remote pmaxhogan/tasker-mcp. Other focus-harvest references include Hermes mobile app, android-global-agent and MAA-Meow. Need verify actual imported code, exact revision and applicable obligations before source publication. GPL reference presence alone does not establish Nova licensing or infringement. No tracked LICENSE, NOTICE or SBOM found in active source tree. Build packaging explicitly excludes META-INF LICENSE/NOTICE/DEPENDENCIES entries; inspected APK ZIPs have no obvious license/notice entries by filename. Some third-party binaries contain license-related classes. A complete attribution review is outstanding.

## 5. System boundary

POCO-Agent runtime is outside active native Git tree; no Git root returned in that directory. Runtime native-tessdata ~23M, node_modules ~211K; LocalAI model directory ~101M. No package.json/package-lock.json/requirements.txt/pyproject.toml found by top-level targeted listing. This does not prove no dependency manifest elsewhere. Runtime has its own backups, receipts and toolchain. Active native source has 11 tracked client files; source vs deployed main client matched in Audit I, but full runtime source parity is unverified. Native APK alone cannot represent complete Nova system reproduction.

## 6. Consolidation implications (analysis, not approved architecture)

Separate canonical source, build inputs, release outputs and local runtime state conceptually. Preserve verified binary identity and signing continuity; reconcile current 5.1.45 working tree and source lineage before describing a release as reproducible. Determine which harvested code is actually incorporated and retain applicable attribution. Verify PTY support per advertised ABI; do not infer universal support from native library packaging. Reuse existing build paths where portable; isolate POCO-specific export/deployment details from portable build if needed. Do not publish credentials, personal state, raw journals or private signing material. No new runtime constraints or source modifications authorized by this report.

## Evidence and remaining work

Paths: active source app/build.gradle.kts, settings.gradle.kts, gradle/wrapper/gradle-wrapper.properties, app/proguard-rules.pro, native/terminal/pty-host.c, app/src/main/java/com/mobilemcp/pro/shell/EmbeddedShellMain.java, app/libs/adb/, vendor-maven/, app/build/outputs/apk/; POCO-Agent/build-sdk and gradle-home; ~/AI-Workspace/Logs/droidpilot-optimization-5145-r8{,-fix}.log; harvest reference LICENSE files. Live RDC inspection, sha256sum, apksigner verify, ZIP metadata on 2026-12-15. One diagnostic 'file' command unavailable, replaced by ls and direct archive inspection. Clean isolated rebuild, complete dependency graph/SBOM and actual code provenance, non-ARM64 tests, release/source consolidation and UX/product decision remain open. Full-system audit remains partial.
