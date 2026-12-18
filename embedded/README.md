# Embedded Desktop Commander and Debian

The optional ARM64 variant runs the upstream Desktop Commander remote CLI and its stdio server under NOVA's Android UID. It keeps the paired Android listener; the Termux client is historical on this deployment. A Debian outage leaves Android commands and local files available. Only Debian requests use SSH.

## Self-hosted build on NOVA (Debian, no Termux installed)

On the migrated POCO, use the Debian-local source checkout at `~/AI-Workspace/Repositories/NOVA`, the existing Android SDK and Gradle cache, Node 24, and the preserved Android ARM64 native payload. No Termux process or package is required for the following reassembly. The native Bionic executables are retained build inputs; this does not claim a full compiler-from-source rebuild of those executables.

```sh
cd "$HOME/AI-Workspace/Repositories/NOVA"
E="$HOME/AI-Workspace/Environments"
export PATH="$E/node24/node_modules/node/bin:$PATH"
export GRADLE_USER_HOME="$E/gradle-home"
export NOVA_NATIVE_PAYLOAD="$E/nova-payload"
unset PREFIX
stage="$E/nova-payload-post-removal"
npm_config_offline=true python3 embedded/prepare.py "$stage"
./gradlew --offline --no-daemon \
  -Pandroid.aapt2FromMavenOverride="$E/bin/aapt2" \
  -PnovaEmbeddedDir="$stage" :app:testDebugUnitTest :app:assembleRelease
```

Use the existing private signing identity, verify its certificate, transfer the signed APK with NOVA's SFTP client, and install using the authenticated native APK installer. Keep the signing key out of Git. The initial migration validation was 5.2.0/code 118; the current installed version is 5.2.7/code 125. Debian-to-Android ACC calls use `nova.cjs exec-android <command>` with a request-scoped private Unix-domain socket forwarded over SSH to the existing authenticated Android listener. No guest TCP listening port is introduced by the default transport. Existing external clients that explicitly require TCP 8765 can use `exec-android-tcp`.

The original Termux-oriented build and enrollment instructions below are historical/alternate builder instructions, not prerequisites for the installed runtime. The active guest uses direct AVF SSH; legacy forwarding instructions below are not the active configuration.

## Build the embedded variant

Use the [POCO build prerequisites](../docs/rebirth.md#build-on-poco) and an Android ARM64 build environment with Bionic Node 24.5 or later, npm, Python 3.11 or later, readelf and the matching shared libraries in the build prefix. This device used Termux as the builder. Keep the staging tree outside the repository and use it only for the payload. The first run installs clean lockfiles using npm ci with scripts disabled. Start with an empty staging tree to reproduce a clean install.

```sh
stage=$(mktemp -d)
# If rg is already installed under $PREFIX/bin the following subshell is optional.
(
  cd "$stage" &&
  apt download ripgrep &&
  dpkg-deb -x ripgrep_*.deb unpack
)
export NOVA_RIPGREP="$stage/unpack$PREFIX/bin/rg"
python embedded/prepare.py "$stage"
bash gradlew --offline -PnovaEmbeddedDir="$stage" \
  -Pandroid.aapt2FromMavenOverride="$PREFIX/bin/aapt2" \
  :app:testDebugUnitTest :app:assembleRelease
```

For a builder with ripgrep installed, omit both the subshell and the export. Check the executable and its dependencies first. A build without either source for ripgrep lacks RDC content search. Omit `--offline` when populating Gradle's caches. Sign for the existing application identity. The default Gradle build without this property still supports the companion-only installation.

The packager includes the Node executable, shared libraries and optional rg as APK native libraries. At runtime, Android supplies the executable paths. The app verifies the ZIP against the digest packaged with it and stages extraction before switching directories. The workspace in `$HOME` is separate from the replaceable JavaScript tree. Keep your files in the workspace. No account, builder home, VM disk or signing material is needed in the source tree. Binaries are local build outputs. Review third-party licensing, provenance and supported Android page sizes before redistributing a build.

## Link and manage the two devices

1. Start the paired NOVA listener. For automatic startup enable its existing resume preference. Open **Device & tools → NOVA RDC → Bật RDC**.
2. Follow the **NOVA · Desktop Commander** notification to enroll a separate device with Desktop Commander. The in-app link is also available by refreshing the panel during enrollment. Leave the original Termux enrollment in place. Verify by running a command on the newly listed **NOVA** device.
3. **Dừng RDC** stops only the in-app remote client. The paired service's **Stop** stops its listener and owned client. Termux's `nova-connect pause` controls the other client. These controls preserve the stored enrollments. Stopping RDC does not shut down Debian.

The remote account can run processes as the Android application, including use of the paired local client, its authorized Android capabilities and the configured guest account. The guest on this POCO has sudo available. Treat access to both RDC devices accordingly. To retire guest access remove only the corresponding NOVA public key from the guest's authorized keys. Unlink the device in Desktop Commander to retire its enrollment. Private credentials are never needed in chat.

## Connect a configured Linux Terminal guest

Start Android's Linux Terminal once and finish its setup. Use the Terminal port controls to forward the guest's key-only SSH service. This deployment reuses the existing enabled `nova-debian-bridge.service`, the verified Ed25519 host key and the shared mount at `/mnt/shared`. The agent does not install a second SSH service, change the VM disk or configure a fixed port. Confirm forwarding and verify the host key independently before provisioning. From the paired companion directory, supply the existing verified connection values.

```sh
python provision_debian.py --user "$GUEST_USER" --port "$FORWARDED_PORT" \
  --known-hosts "$VERIFIED_HOSTS" --identity "$EXISTING_GUEST_KEY"
```

NOVA generates its own Ed25519 key in its private home. The helper verifies the existing SSH account, appends just the public key if missing, stores the host pin and connection profile in NOVA and executes a real guest probe. The helper uses the original account key only in the original client. On a new guest, establish the equivalent service and verified host entry first. The packaged client can also supply its public key with the `identity` action and accept a verified `username`, `port` and OpenSSH SHA256 `fingerprint` with `configure`.

## Use the NOVA device

```sh
node "$NOVA" node
node "$NOVA" diagnostics
node "$NOVA" android core
node "$NOVA" android capability '{"op":"computing","action":"status"}'
node "$NOVA_TERMINAL" -c 'id -u' </dev/null
node "$NOVA" probe
node "$NOVA" exec 'git --version && python3 -V'
node "$NOVA" pty 'bash -i'
node "$NOVA" put "$HOME/input.txt" /mnt/shared/input.txt
node "$NOVA" get "$HOME/report.txt" /mnt/shared/report.txt
```

The local path precedes the guest path in **both** SFTP directions. Use new destinations. A successful transfer returns a byte count and SHA-256. On this device the shared mount maps to Android Download. Keep secrets in private storage. Use RDC's process input and output tools to interact with a PTY. For work that needs to outlive an SSH connection, use the guest's own job manager and check its outcome from a later session.

Android UI operations without an explicit display ID use NOVA’s own secondary display. Pass `display_id: 0` only for intentional physical-screen interaction; existing external secondary display IDs are preserved. The default does not switch an app that is already active on the physical screen into the agent display. The Android and Debian displays are separate and released by Disconnect & Exit.

The authenticated `computing` operation exposes `status`, `start`, `stop`, `authorize`, `vm_start`, `vm_resume`, `node`, `diagnostics`, `identity`, `configure`, `probe`, `exec`, `pty`, `exercise`, `put` and `get`. The structured command form takes `command` and optional `stdin`. It returns separate streams and the exit status. Use the direct CLI for interactive or long-running work. API requests inherit the caller's deadline.

**Khởi động Debian cùng NOVA** opts into a startup check and wake on demand. With this preference on, direct CLI work can request launch on the managed secondary display when SSH is unavailable. The guest readiness check is independent of RDC startup. The CLI retries transient connection errors before dispatch for up to the configured window (default 60 seconds, `NOVA_VM_WAIT_MS`). A probe by itself never launches the VM. Structured callers can request `vm_start` explicitly and use `wait_ms` on the subsequent guest operation. A launch request does not prove SSH availability. The Debian task is excluded from the user-facing Recent Apps list using the Android activity flag. Clear All behavior remains device-dependent. The isolated display stays owned by NOVA until disconnect; if the backend is unavailable, the status reports the error rather than opening Terminal on display 0. The build uses NOVA_SCRCPY_SERVER pointing to the audited focus-isolation server; it is bundled in the APK and needs no Termux at runtime. Authentication and pin failures require checking the account or verified key. For an interrupted command with unknown outcome, inspect the guest before deciding whether to repeat it.

See the [POCO results and limitations](../docs/acceptance/2026-12-16-Embedded-RDC-Debian.md) for the command sequence and evidence.

### Guest-to-Android transport

Use `node "$NOVA" exec-android '...'` with the first-party runtime client. It receives `NOVA_ANDROID_SOCKET` (a private per-invocation Unix-domain socket) and does not open a guest TCP listening port. The current guest uses direct AVF SSH on port 22; the legacy 18765 bridge is disabled. Existing external clients that explicitly require TCP 8765 can use `exec-android-tcp`. No Android permission is granted by this transport. Update the migrated first-party runtime client from `runtime/poco-android.cjs`; its TCP default remains compatible when the socket environment variable is absent.

### Cached self-hosted build without daemon-port prompts

For the migrated Debian build environment, use the existing cached distribution and payload:

```sh
tools/build-local-offline.sh :app:testReleaseLocal :app:assembleRelease
```

The local build starts Gradle directly in its matching JVM with the existing instrumentation agent and runs Kotlin in-process. The local JUnit task runs the compiled release tests with their Gradle runtime classpath via JUnitCore rather than the TCP test-worker protocol. Standard connected builds and Gradle test tasks remain available. Legacy Android Terminal port forwarding is managed by the OS; the current deployment does not use 18765. Internal build ports do not need Android host forwarding; do not grant them just to run a build.

### Direct AVF guest SSH (existing guest account)

For the POCO guest with the existing Debian SSH service reachable on its private AVF link, use the authenticated `migrate-direct` computing action. It verifies the previously pinned host key and account before switching the private profile to SSH port 22. It uses the current AVF interface and its existing neighbor table, not a network scan. The old forwarding profile is retained privately. After a real direct command and Unix socket ACC verification, disable only the now-redundant NOVA-specific guest bridge service; do not change Android Terminal port permissions or its notifications. Ordinary legacy forwarding remains available through the original configure action.
