#!/usr/bin/env bash
set -Eeuo pipefail
# POCO names are canonical; the existing build variables remain compatible.
if [ -n "${POCO_BUILD_PAYLOAD:-}" ]; then export NOVA_BUILD_PAYLOAD="$POCO_BUILD_PAYLOAD"; fi
if [ -n "${POCO_ENVIRONMENT_DIR:-}" ]; then export NOVA_ENVIRONMENT_DIR="$POCO_ENVIRONMENT_DIR"; fi
if [ -n "${POCO_NATIVE_PAYLOAD:-}" ]; then export NOVA_NATIVE_PAYLOAD="$POCO_NATIVE_PAYLOAD"; fi
if [ -n "${POCO_OMIT_SOURCE_MAPS:-}" ]; then export NOVA_OMIT_SOURCE_MAPS="$POCO_OMIT_SOURCE_MAPS"; fi
if [ -n "${POCO_RELEASE_KEYSTORE:-}" ]; then export NOVA_RELEASE_KEYSTORE="$POCO_RELEASE_KEYSTORE"; fi
if [ -n "${POCO_RELEASE_KEY_ALIAS:-}" ]; then export NOVA_RELEASE_KEY_ALIAS="$POCO_RELEASE_KEY_ALIAS"; fi
umask 077
action=${1:?Usage: poco-release.sh build|sign|install|setup}
config="${XDG_CONFIG_HOME:-$HOME/.config}/nova-release"
envdir="${NOVA_ENVIRONMENT_DIR:-$HOME/AI-Workspace/Environments}"
releases="$HOME/AI-Workspace/Releases"
sdk="$envdir/android-sdk"
signer="$sdk/build-tools/34.0.0/apksigner"
pkg=com.mobilemcp.pro
# The Android SDK's zipalign is x86-64; use the same guest emulation
# already used for aapt2, independently of Debian's ADB library ABI.
zipalign_check() {
  local tool="$sdk/build-tools/34.0.0/zipalign"
  if [[ "$(uname -m)" == aarch64 ]]; then
    /usr/bin/qemu-x86_64 -L /usr/x86_64-linux-gnu "$tool" -c -p 4 "$1"
  else
    "$tool" -c -p 4 "$1"
  fi
}
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"

# Signing and device pairing are local owner setup, never repository secrets.
setup() {
  mkdir -p "$config"
  chmod 700 "$config"
  read -r -s -p 'Existing keystore password: ' password; printf '\n'
  printf '%s\n' "$password" > "$config/keystore.pass"
  unset password
  chmod 600 "$config/keystore.pass"
  read -r -p 'Wireless debugging pairing address (IP:port): ' pairing
  adb pair "$pairing"
  read -r -p 'Wireless debugging connection address (IP:port): ' target
  adb connect "$target"
  test "$(adb -s "$target" get-state)" = device
  serial="$(adb -s "$target" shell getprop ro.serialno | tr -d '\r\n')"
  test -n "$serial"
  adb -s "$target" shell pm path "$pkg" | grep -q '^package:'
  printf '%s\n' "$serial" > "$config/device.serial"
  printf '%s\n' "$target" > "$config/device.endpoint"
  printf 'Signing configuration and ADB pairing ready.\n'
}
if [[ "$action" == setup ]]; then setup; exit; fi

sha="$(git rev-parse HEAD)"
out="$releases/ci/$sha"
mkdir -p "$out"
unsigned="$out/POCO-$sha-unsigned.apk"
signed="$out/POCO-$sha-arm64.apk"
reference="$releases/NOVA-5.2.7-arm64.apk"
cert() {
  "$signer" verify --print-certs "$1" | sed -n 's/^Signer #1 certificate SHA-256 digest: //p'
}
case "$action" in
  build)
    export ANDROID_HOME="$sdk" ANDROID_SDK_ROOT="$sdk"
    # Use the verified upstream payload; caller-supplied payloads remain supported.
    if [[ -z "${NOVA_NATIVE_PAYLOAD:-}" ]]; then
      export NOVA_NATIVE_PAYLOAD="$envdir/nova-payload-upstream-463d499"
      if [[ ! -f "$NOVA_NATIVE_PAYLOAD/native-provenance.json" ]]; then
        python3 tools/prepare-native-upstream.py \
          "$envdir/native-upstream-463d499/candidate.zip" \
          "$envdir/nova-payload-527" "$NOVA_NATIVE_PAYLOAD" \
          --sha256 18644a76af0efb7781ed65aa18da7073f6871539cf34b81e3ab356db85f49e16
      fi
    fi
    export NOVA_BUILD_PAYLOAD="${NOVA_BUILD_PAYLOAD:-$envdir/nova-payload-ci}"
    # Match the verified slim release; keep source maps available for debug builds.
    export NOVA_OMIT_SOURCE_MAPS="${NOVA_OMIT_SOURCE_MAPS:-1}"
    printf 'sdk.dir=%s\n' "$sdk" > local.properties
    bash tools/build-local-offline.sh :app:testReleaseLocal :app:assembleRelease 2>&1 | tee "$out/build.log"
    cp app/build/outputs/apk/release/app-release-unsigned.apk "$unsigned"
    zipalign_check "$unsigned"
    sha256sum "$unsigned"
    ;;
  sign)
    test -s "$config/keystore.pass" || { echo 'One-time signing setup required (tools/poco-release.sh setup).'; exit 1; }
    test -f "$unsigned"
    keystore="${NOVA_RELEASE_KEYSTORE:-$HOME/AI-Workspace/PrivateMigration/.android/debug.keystore}"
    alias="${NOVA_RELEASE_KEY_ALIAS:-androiddebugkey}"
    expected="$(cert "$reference")"
    test -n "$expected"
    "$signer" sign --ks "$keystore" --ks-key-alias "$alias" \
      --ks-pass "file:$config/keystore.pass" \
      --out "$signed" "$unsigned" </dev/null
    actual="$(cert "$signed")"
    test "$actual" = "$expected"
    zipalign_check "$signed"
    sha256sum "$signed" | tee "$out/signed.sha256"
    ;;
  install)
    test -f "$signed"
    test "$(cert "$signed")" = "$(cert "$reference")"
    test -s "$config/device.serial" && test -s "$config/device.endpoint" || {
      echo 'One-time device pairing required (tools/poco-release.sh setup).'; exit 1; }
    expected_serial="$(cat "$config/device.serial")"
    target="$(cat "$config/device.endpoint")"
    # Reuse a connected, already authenticated device or the saved endpoint.
    # Never scan a network or accept a different Android device.
    matches=()
    while read -r candidate state _; do
      if [[ "$state" == device ]] && [[ "$(adb -s "$candidate" shell getprop ro.serialno | tr -d '\r\n')" == "$expected_serial" ]]; then
        matches+=("$candidate")
      fi
    done < <(adb devices | tail -n +2)
    if (( ${#matches[@]} > 0 )); then
      target="${matches[0]}"
    else
      adb connect "$target" || true
      test "$(adb -s "$target" get-state)" = device || {
        echo 'Paired ADB endpoint unavailable; check Wireless debugging address.'; exit 1; }
    fi
    test "$(adb -s "$target" shell getprop ro.serialno | tr -d '\r\n')" = "$expected_serial"
    adb -s "$target" shell pm path "$pkg" | grep -q '^package:'
    # Persist only the authenticated, identity-verified wireless endpoint.
    if [[ "$target" == *:* ]]; then
      endpoint_tmp="$(mktemp "$config/device.endpoint.XXXXXX")"
      printf '%s\n' "$target" > "$endpoint_tmp"
      mv "$endpoint_tmp" "$config/device.endpoint"
    fi
    hash="$(sha256sum "$signed" | cut -d' ' -f1)"
    adb -s "$target" install -r "$signed"
    base="$(adb -s "$target" shell pm path "$pkg" | tr -d '\r' | sed -n '1s/^package://p')"
    test -n "$base"
    installed="$(adb -s "$target" shell sha256sum "$base" | cut -d' ' -f1)"
    test "$installed" = "$hash"
    # PackageUpdateReceiver restarts the existing service according to its
    # saved preferences. Do not launch the physical UI or force-start it.
    for i in $(seq 1 30); do
      if adb -s "$target" shell dumpsys activity services "$pkg/.service.ConnectionForegroundService" | grep -q 'isForeground=true'; then
        printf 'APK_INSTALLED_SHA256=%s\nPOCO_FOREGROUND_SERVICE=ready\n' "$installed" | tee "$out/deploy.receipt"
        exit 0
      fi
      sleep 2
    done
    printf 'APK_INSTALLED_SHA256=%s\nPOCO_FOREGROUND_SERVICE=unverified\n' "$installed" | tee "$out/deploy.receipt"
    exit 1
    ;;
  *) echo "Unknown stage: $action"; exit 2 ;;
esac
