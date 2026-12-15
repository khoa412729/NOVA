#!/usr/bin/env bash
# Android NDK r23+ on Linux/macOS, or Termux clang for the local architecture.
set -euo pipefail
cd "$(dirname "$0")"
out=../../app/src/main/assets/terminal
mkdir -p "$out"
build() {
  "$2" -O2 -fPIE -pie -Wall -Wextra -Wl,--strip-all -o "$out/pty-host-$1" pty-host.c
}
if [[ -n ${ANDROID_NDK_HOME:-} ]]; then
  host=${NDK_HOST_TAG:-$(uname -s | tr '[:upper:]' '[:lower:]')-x86_64}
  bin=$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/$host/bin
  build arm64-v8a "$bin/aarch64-linux-android30-clang"
  build armeabi-v7a "$bin/armv7a-linux-androideabi30-clang"
  build x86 "$bin/i686-linux-android30-clang"
  build x86_64 "$bin/x86_64-linux-android30-clang"
else
  build "$(getprop ro.product.cpu.abi)" clang
fi
