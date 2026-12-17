#!/bin/sh
# Cached NOVA build without Gradle/Kotlin daemon listening ports.
# Ordinary connected builds and arbitrary Debian commands remain unchanged.
set -eu
# POCO names are canonical; the existing build variables remain compatible.
if [ -n "${POCO_ADB_DEPENDENCY_CACHE:-}" ]; then export NOVA_ADB_DEPENDENCY_CACHE="$POCO_ADB_DEPENDENCY_CACHE"; fi
if [ -n "${POCO_BUILD_PAYLOAD:-}" ]; then export NOVA_BUILD_PAYLOAD="$POCO_BUILD_PAYLOAD"; fi
if [ -n "${POCO_ENVIRONMENT_DIR:-}" ]; then export NOVA_ENVIRONMENT_DIR="$POCO_ENVIRONMENT_DIR"; fi
if [ -n "${POCO_NATIVE_PAYLOAD:-}" ]; then export NOVA_NATIVE_PAYLOAD="$POCO_NATIVE_PAYLOAD"; fi
cd "$(dirname "$0")/.."
E="${NOVA_ENVIRONMENT_DIR:-$HOME/AI-Workspace/Environments}"
export GRADLE_USER_HOME="${GRADLE_USER_HOME:-$E/gradle-home}"
# A clean checkout intentionally excludes the ADB jars/AARs. Restore the
# already verified local artifacts, then use the existing upstream fetch/check.
adb_cache="${NOVA_ADB_DEPENDENCY_CACHE:-$E/adb-dependencies}"
mkdir -p app/libs/adb
while read -r digest artifact; do
  cached="$adb_cache/${artifact##*/}"
  if [ ! -e "$artifact" ] && [ -f "$cached" ] &&
     printf '%s  %s\n' "$digest" "$cached" | sha256sum -c --status; then
    cp "$cached" "$artifact"
  fi
done < adb.sha256
bash tools/prepare-adb.sh
export PATH="$E/node24/node_modules/.bin:$PATH"
export NOVA_NATIVE_PAYLOAD="${NOVA_NATIVE_PAYLOAD:-$E/nova-payload-post-removal}"
stage="${NOVA_BUILD_PAYLOAD:-$E/nova-payload-local}"
mkdir -p "$stage"
for tree in clean js; do
  if [ ! -d "$stage/$tree/node_modules" ] && [ -d "$NOVA_NATIVE_PAYLOAD/$tree/node_modules" ]; then
    mkdir -p "$stage/$tree"
    cp -a "$NOVA_NATIVE_PAYLOAD/$tree/." "$stage/$tree/"
  fi
done
npm_config_offline=true python3 embedded/prepare.py "$stage"
version=$(sed -n 's/.*gradle-\([0-9.]*\)-bin.zip.*/\1/p' gradle/wrapper/gradle-wrapper.properties)
launcher=$(find "$GRADLE_USER_HOME/wrapper/dists" -name "gradle-launcher-$version.jar" -print -quit)
test -f "$launcher"
agent="$(dirname "$launcher")/agents/gradle-instrumentation-agent-$version.jar"
# Match the cached distribution's launcher JVM to this project's Gradle JVM.
# Retain Gradle's own instrumentation agent; no Java security changes.
jvmargs=$(sed -n 's/^org.gradle.jvmargs=//p' gradle.properties)
exec java \
 --add-opens=java.base/java.util=ALL-UNNAMED \
 --add-opens=java.base/java.lang=ALL-UNNAMED \
 --add-opens=java.base/java.lang.invoke=ALL-UNNAMED \
 --add-opens=java.prefs/java.util.prefs=ALL-UNNAMED \
 --add-opens=java.base/java.nio.charset=ALL-UNNAMED \
 --add-opens=java.base/java.net=ALL-UNNAMED \
 --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED \
 $jvmargs -Duser.country -Duser.language=en -Duser.variant \
 -javaagent:"$agent" -cp "$launcher" org.gradle.launcher.GradleMain \
 --offline --no-daemon -Pkotlin.compiler.execution.strategy=in-process \
 -PnovaEmbeddedDir="$stage" -Pandroid.aapt2FromMavenOverride="$E/bin/aapt2" "$@"
