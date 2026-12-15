#!/data/data/com.termux/files/usr/bin/bash
set -eu
cd "$HOME/AI-Workspace/Runtime/POCO-Agent"
focus() { adb shell dumpsys window | grep -m1 mCurrentFocus; }
started=$(date "+%m-%d %H:%M:%S.%3N")
before=$(focus)
echo "Before $before"
if [[ ${1:-} != --check ]]; then
  adb install -r "${1:?Pass the absolute DroidPilot APK path or --check}"
fi
installed=$(adb shell dumpsys package com.mobilemcp.pro | sed -n 's/.*versionName=//p' | head -1)
echo "Installed: $installed"
# PackageUpdateReceiver handles startup. Never launch an activity to test it.
# Cover a complete reconnect backoff cycle, without launching MainActivity.
deadline=$((SECONDS + ${DROIDPILOT_START_TIMEOUT_SECONDS:-75}))
delay=0
while true; do
  sleep "$delay"
  if node droidpilot.cjs capability '{"op":"device"}' | grep -q '"ok":true'; then
    echo 'Authenticated server OK'
    break
  fi
  if (( SECONDS >= deadline )); then echo 'Server unavailable after update' >&2; exit 1; fi
  if (( delay < 3 )); then delay=$((delay+1)); fi
done
ui_rc=0
if core=$(node droidpilot.cjs core 2>&1); then
  reported=$(printf '%s' "$core" | node -p 'JSON.parse(require("fs").readFileSync(0,"utf8")).data.version')
  echo "Core: $reported"
  if [[ "$installed" != "$reported" ]]; then echo "Version mismatch" >&2; ui_rc=1; fi
else
  echo "Core unavailable: $core" >&2
  ui_rc=1
fi
if ui=$(node droidpilot.cjs ui-current 2>&1); then
  echo "$ui"
elif [[ "$ui" == *"Requested window unavailable or device locked"* ]]; then
  echo "UI unavailable: $ui"
  adb shell dumpsys accessibility | grep -E 'Crashed services|Binding services' || true
else
  echo "$ui" >&2
  ui_rc=1
fi
after=$(focus)
echo "After $after"
if [[ "$before" != "$after" ]]; then echo 'Focus changed during check, cause unknown'; fi
if events=$(adb shell "logcat -b events -d -T '$started' -s input_focus"); then
  printf '%s\n' "$events" | awk '/Focus entering/ {n++; if(index($0,"com.mobilemcp.pro/")) pilot++} END {print "Focus entries:",n+0,"DroidPilot entries:",pilot+0}'
else
  echo 'Focus history unavailable'
fi
exit "$ui_rc"
