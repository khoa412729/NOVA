#!/usr/bin/env bash
# Termux helper builds. Keep the target runtime's local state outside this script.
set -euo pipefail
cd "$(dirname "$0")/../runtime"
sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/AI-Workspace/Environments/build-sdk}}
platform=${ANDROID_PLATFORM:-34-ext12}
android=$sdk/platforms/android-$platform/android.jar
d8=$sdk/build-tools/${ANDROID_BUILD_TOOLS:-34.0.0}/d8
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
clang -O3 -fPIC -shared visual_match_accel.c -o "$temp/libpoco_visual_match.so"
clang -O2 virtual_frame_capture.c -lX11 -o "$temp/virtual_frame_capture"
javac -source 8 -target 8 -classpath "$android" -d "$temp" LocalVideoStream.java
bash "$d8" --min-api 30 --lib "$android" --output "$temp/local-video-control.jar" "$temp"/LocalVideoStream*.class
for file in local-video-control.jar libpoco_visual_match.so virtual_frame_capture; do
  mv "$temp/$file" "./$file"
done
