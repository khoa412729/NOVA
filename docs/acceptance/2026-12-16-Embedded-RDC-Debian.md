# Embedded RDC and Android Linux Terminal on POCO

16 December 2026 ICT · Android 16, HyperOS 3 · 5.1.52-nova, code 112, protocol 2

**Result.** ChatGPT selected the newly linked **NOVA** device and ran the upstream RDC client and its stdio server inside the Android application. It retrieved the live Android catalog, ran Git and Python on Debian over SSH, transferred data using SFTP, generated a PDF in the app and read it back through RDC. The separate **POCO** client remained installed and connected in Termux. [Setup and commands](../../embedded/README.md) · [Previous hardware reboot trials](2026-12-16-Unified-Connectivity.md)

## Build and enrollment

The starting revision was 6d34643. The owner supplied the cumulative Update 19 research report. We reused the Terminal port forward, the enabled guest SSH service, verified host key, Android shared folder and the paired listener. System Terminal continues to own the VM, forwarding and its guest services. No change to Android permissions or Termux launch configuration was needed in this round.

The deployment used Bionic Node 24.23.0, Desktop Commander 0.3.6, ssh2 1.17.0 and ripgrep 16.0.0. Native dependencies were collected from the build prefix. The ripgrep package was unpacked in staging without installing it into the running companion. The app supplies its own executable search path and Node's bundled TLS roots. A test against the remote service returned HTTP 200 with TLS verification enabled. The owner completed the official device flow for NOVA. The app generated a new client key. Only its public part was appended to the existing guest account. The profile uses the verified Ed25519 server pin. Both enrollments and the VM profile survived APK replacement.

The final installed APK was 101,491,656 bytes. The signer matched the prior release. Android's installed package digest matched the signed staging output and a separate read via Embedded Shell.

```text
SHA-256  62c2b0eb4efa3d776b510e61f70405169992c3c5fff62793d5359c87ced98d96
```

The build ran on the POCO. The app's existing foreground service owns the embedded client, with independent preparation of the optional guest. A successful CLI startup is a local observation. The acceptance criterion was a new command delivered from the hosted connector and a verified result.

## Failures and corrections

- The Android app could not rely on the builder's CA store. The embedded process uses Node's public roots. A timestamp prefix on the verification link also prevented the Android notification from appearing initially. The host now passes the verification URL through the child pipe and persists only short diagnostic categories.
- A short SSH command could finish before the exit handler was attached. Completion now uses the exit tuple on channel close. An unknown outcome is surfaced without replay.
- OpenSSH's SFTP v3 rename used a hard link on the shared VirtioFS mount. The guest rejected that operation despite ordinary rename succeeding. Transfers now create new targets exclusively. Repeated uploads and downloads against existing destinations were rejected. The original hashes remained unchanged.
- An attempt to launch the system Terminal on an app-private display was denied by Android. The working path uses the exported VM_TERMINAL action with NEW_DOCUMENT and makeTaskLaunchBehind. No display was left allocated.
- Both original clients lacked working content search in the initial comparison. Packaging rg and its native dependency fixed the embedded client's search. The upstream stdio process also started commands inside the replaceable JS directory. Its working directory now resolves to persistent HOME and the test input survived package replacement.

## Lifecycle observations

1. During development on 5.1.51, a transient Debian systemd job remained active after its SSH channel ended. A separate request checked it, cancelled it and confirmed inactivity. An interactive hosted PTY received Vietnamese text and returned a 24 by 80 terminal size.
2. At 15:38:47 the authorized guest reboot shut down the VM. Its launcher service disappeared and SSH returned ECONNREFUSED. ChatGPT could still read an app file, query Android and use Binder shell UID 2000. The phone itself stayed on the same boot.
3. On the first 5.1.52 build, after the owner-authorized enrollment, the Debian resume preference was enabled. At 15:43:27 a new hosted guest command encountered the stopped VM and requested background startup. The result came back in about 13 seconds. The guest boot identity changed and SSH, ttyd, avahi_ttyd and forwarder-guest-launcher were all active. Git and Python ran under the configured guest account. The physical foreground package before and after was identical. This was one guest reboot across the development builds.
4. The final 5.1.52 build added working search, persistent cwd and separate guest startup work. Package replacement restored the paired listener, Accessibility, both shell paths, the new remote session and a successful SSH probe against the running guest. No browser or user interaction was needed. The boot count remained 34.
5. At 15:51:49, with no active remote sessions, a targeted SIGTERM ended just the embedded remote CLI. Within the next 12-second observation the same Android service had supervised one restart. Exactly one new CLI and one stdio worker were present. A new ChatGPT request transferred an input, computed the sum 15 and maximum gamma 8 on Debian, and retrieved the JSON with matching SHA-256.
6. An explicit stop through the computing API left zero embedded Node workers after nine seconds. The paired client still executed a Debian probe. Explicit start restored one pair of processes, and a fresh hosted command returned the guest account and architecture.

## Real work on the final package

| Path | Verified result |
| --- | --- |
| ChatGPT → NOVA → Android → Debian → NOVA | [Hosted acceptance](../../runtime/tests/device_hosted.cjs) read the live version and 72 native operations, checked shell UID 2000, used SFTP in both directions, staged the input in Git, processed the exact staged bytes with Python and verified SHA-256. The bundled pdf-lib generated a one-page catalog summary. RDC read the expected version, count, architecture and digest. The cloud copy matched the guest workflow output. |
| NOVA app UID → forwarded SSH | [Computing acceptance](../../runtime/tests/device_computing.py) verified UTF-8 stdin, separate stdout and stderr, exit 23, PTY input and resize from 25×83 to 39×106, and four concurrent channels. |
| Debian ↔ Android Download | Python generated a 131,091-byte artifact in a temporary Git repository. SFTP moved it through the app's private bridge to VirtioFS. Android verified the content and wrote 65,554 different bytes. Debian verified the new digest. |
| Hosted file tools | Both devices wrote and read the same XLSX cell range, extracted the expected PDF text and returned PNG data. Hosted search on NOVA completed with the expected one result and context. Termux still lacked rg. |
| Existing companion → ADB and Embedded Shell | The unchanged [connectivity](../../runtime/tests/device_connectivity.py) and [production](../../runtime/tests/device_production.py) workflows verified Clock stopwatch, timer, original tab and Android version in Settings on secondary displays 19–22. Ten JPEGs passed display, geometry and mapping assertions. Seven capture interval rejections recovered, with zero callback timeouts. |
| Companion file and receipt workflow | Discovery returned 34 typed operations and 37 aliases. Idempotency, resume across processes, interruption after a committed step, observation-only adaptive resume and the 131,083-byte file round trip passed. Process and persistent transfer times were 6,677 and 1,158 ms. |
| Final cleanup | No active native jobs or cached secondary displays. Only display 0 remained. The private bridge returned to 28 files. Test files and guest work directories used for the successful workflows were removed. The Termux recovery job and all four auto-start settings remained present. |

To reproduce the hosted test, place the checked-in script in the NOVA workspace with RDC's write_file. Run `node device_hosted.cjs catalog.pdf` with a fresh output name, collect the process result, then use read_file on the PDF. The separate Python test runs from the paired companion with the runtime on PYTHONPATH and `--bridge` pointing to the app's private bridge directory on the phone.

The local suites passed 55 Android unit tests, 19 Python tests, 15 Node tests including three host regressions, and six direct retry cases. The first POCO run of the authorization unit test inherited the remote worker environment from its test runner. The corrected test models the app-launched CLI separately and a new case checks that nested commands leave enrollment status untouched. Both the POCO checkout and cloud checkout passed.

## Limits

- Android's earlier 30-second Terminal discovery failure was not reproduced during the successful launch. No evidence establishes that its root cause has been eliminated. Repeated cold starts, prolonged idle, force-stop and a complete phone reboot with this new payload remain unverified. Hardware reboot evidence belongs to 5.1.50.
- Upstream write_pdf could not provision its browser on Android ARM64 on either device. The independent PDF generation workflow above uses pdf-lib. The native sharp addon still failed to load on NOVA. Reading an existing PNG did not exercise conversion or resizing.
- The app can operate independently of the Termux client for the demonstrated paths. It has its own UID, workspace and permissions. The original build environment, model files, typed plans and other companion workloads remain in Termux. No claim of complete replacement or public binary distribution is made.
