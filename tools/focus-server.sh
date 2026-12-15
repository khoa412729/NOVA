#!/usr/bin/env bash
# Run in a disposable build directory with Android SDK 37.2 and build-tools 37.0.0.
set -euo pipefail
base=$(cd "$(dirname "$0")/.." && pwd)
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
git clone --filter=blob:none --no-checkout https://github.com/Genymobile/scrcpy.git "$temp/scrcpy"
cd "$temp/scrcpy"
git checkout --detach 3d624f8bab1295f3e8afc104296024128f62189a
git apply "$base/runtime/scrcpy-focus.patch"
mkdir -p "$temp/out"
BUILD_DIR="$temp/out" bash "$temp/scrcpy/server/build_without_gradle.sh"
mv "$temp/out/scrcpy-server" "$base/runtime/scrcpy-focus-server"
