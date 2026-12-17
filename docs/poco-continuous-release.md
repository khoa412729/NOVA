# POCO continuous release

An owner-authorized push to the active development branch `rebirth` queues a release on the enrolled NOVA-POCO runner. Pull requests are not deployment triggers. The existing cached native payload is reused; upstream native rebuild is independent. The runner uses its own checkout, not the user's working tree.

One-time setup, run interactively in Debian from a checkout containing the release script:

```bash
bash tools/poco-release.sh setup
```

Enter the existing keystore password locally, then Android's Wireless debugging pairing address/code and the debugging connection address. The password and paired device identity are stored only in the private Debian configuration directory; no signing credentials are committed or uploaded. The setup retains the existing APK certificate and Android package. ADB pairing is authorized by Android; the existing NOVA-embedded ADB identity is not exported.

Each push builds and tests the APK, signs against the current release certificate, installs without uninstalling and verifies the installed bytes plus the foreground service. Receipts and build logs live under `~/AI-Workspace/Releases/ci/<commit>`. RDC connectivity itself is not asserted by the foreground-service check. If the Android debugging port changes and the ADB server has no authenticated active device, the endpoint must be refreshed; mDNS was not discoverable on the AVF link during initial setup. Debian/runner must be online to receive the job. No native rebuild is required for a Kotlin/UI-only release.
