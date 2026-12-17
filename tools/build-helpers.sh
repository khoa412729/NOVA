#!/usr/bin/env bash
# Compile for the guest libc. Android supplies the display helper from the installed APK.
set -euo pipefail
cd "$(dirname "$0")/../runtime"
target="${1:-$PWD/libpoco_visual_match.so}"
temp="$(mktemp "$target.XXXXXXXX")"
trap 'rm -f "$temp"' EXIT
"${CC:-cc}" -O3 -fPIC -shared -Wall -Wextra -Werror visual_match_accel.c -o "$temp"
python3 - "$temp" <<'PY'
import ctypes, sys
lib = ctypes.CDLL(sys.argv[1])
assert hasattr(lib, "poco_coarse_scores")
PY
chmod 700 "$temp"
mv "$temp" "$target"
