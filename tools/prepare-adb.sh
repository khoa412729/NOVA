#!/usr/bin/env bash
# Use existing matching artifacts offline. Only fetch missing files.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p app/libs/adb
while read -r digest path; do
    file=${path##*/}
    central=https://repo.maven.apache.org/maven2
    case "$file" in
      bc*.jar) url="$central/org/bouncycastle/${file%-1.81.jar}/1.81/$file" ;;
      conscrypt*) url="$central/org/conscrypt/conscrypt-android/2.5.3/$file" ;;
      libadb*) url="https://jitpack.io/com/github/MuntashirAkon/libadb-android/3.1.1/$file" ;;
      spake2*) url="https://jitpack.io/com/github/MuntashirAkon/spake2-java/spake2-android/2.2.1/$file" ;;
      *) exit 1 ;;
    esac
    if [[ ! -e $path ]]; then
        tmp=$(mktemp "$path.XXXXXXXX")
        trap 'rm -f "$tmp"' EXIT
        curl --fail --location --retry 2 "$url" -o "$tmp"
        echo "$digest  $tmp" | sha256sum -c -
        mv "$tmp" "$path"
        trap - EXIT
    fi
done < adb.sha256
sha256sum -c adb.sha256
