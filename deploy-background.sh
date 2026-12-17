#!/usr/bin/env bash
set -eu
# Keep the original Gradle/CLI entry point on the same deploy and readback path as CI.
exec python3 "$(dirname "$0")/tools/deploy.py" "$@"
