#!/usr/bin/env python3
"""Install POCO in place and independently read the installed bytes and live listener."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
import poco_connect as link
from surface_display import secondary_display

PACKAGE = "com.mobilemcp.pro"
TERMINAL = "com.android.virtualization.terminal/.MainActivity"
SERVICE = PACKAGE + "/.service.ConnectionForegroundService"


def tasks(raw):
    """Only resumed activities, indexed by logical display. Never use global focus."""
    result = {}
    current = None
    for line in raw.splitlines():
        display = re.match(r"^\s*Display #(\d+)\b", line)
        if display:
            current = int(display[1])
        if current is None:
            continue
        activity = re.search(r"topResumedActivity=ActivityRecord\{\S+ u\d+ (\S+) t(\d+)", line)
        if activity:
            result[current] = (activity[1], int(activity[2]))
    return result


def write_receipt(path, **fields):
    text = "".join(f"{k}={v}\n" for k, v in fields.items())
    if path:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    print(text, end="", flush=True)


def until(read, reason, seconds):
    end = time.monotonic() + seconds
    backoff = .1
    while True:
        result = read()
        if result:
            return result
        remaining = end - time.monotonic()
        if remaining <= 0:
            raise RuntimeError(reason)
        time.sleep(min(remaining, backoff))
        backoff = min(1, backoff * 1.5)


class Device:
    def __init__(self, target, runtime, timeout):
        self.target = target
        self.runtime = runtime
        self.timeout = timeout
        self.adb = ["adb", "-s", target]

    def shell(self, *args):
        return link.adb_output("-s", self.target, "shell", *args, timeout=15)

    def activity(self):
        return tasks(self.shell("dumpsys activity activities | grep -E '^Display #|topResumedActivity='"))

    def displays(self):
        return {int(v) for v in self.shell("cmd display get-displays -i").splitlines() if v.isdigit()}

    def installed(self):
        package = self.shell("pm path", PACKAGE).splitlines()
        if not package or not package[0].startswith("package:/data/app/"):
            raise RuntimeError("Could not verify installed POCO package")
        base = package[0].removeprefix("package:")
        digest = self.shell("sha256sum", base).split(" ", 1)[0]
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise RuntimeError("Could not read installed APK digest")
        return base, digest

    @contextlib.contextmanager
    def client(self):
        # Reuse the authenticated companion without a new TCP listener or copying its token.
        with tempfile.TemporaryDirectory() as temp:
            socket = temp + "/android.sock"
            local = "localfilesystem:" + socket
            p = subprocess.run(self.adb + ["forward", "--no-rebind", local, "tcp:8765"],
                               capture_output=True, timeout=10)
            if p.returncode:
                raise RuntimeError("Paired ADB socket forwarding failed")
            try:
                def call(command, **params):
                    cmd = ["node", str(self.runtime / "droidpilot.cjs"), command, json.dumps(params)]
                    try:
                        p = subprocess.run(cmd, env=dict(os.environ, POCO_ANDROID_SOCKET=socket),
                                           stdin=subprocess.DEVNULL, capture_output=True,
                                           text=True, timeout=self.timeout)
                        reply = json.loads(p.stdout) if not p.returncode else {}
                    except (subprocess.TimeoutExpired, json.JSONDecodeError):
                        return None
                    return reply.get("data") if reply.get("ok") else None
                yield call
            finally:
                link.adb_output("-s", self.target, "forward", "--remove", local)

    def move(self, task, source, target):
        if (source <= 0 or target <= 0 or source == target
                or self.activity().get(source) != (TERMINAL, task)):
            raise RuntimeError("Owned Terminal task changed before handoff")
        self.shell("am display move-stack", str(task), str(target))
        until(lambda: self.activity().get(target) == (TERMINAL, task),
              "Terminal handoff not observed", self.timeout)

    @contextlib.contextmanager
    def preserve_guest(self, base, info, call):
        # APK replacement closes the old app's Binder stdin, removing its virtual
        # display and stopping the Debian VM. Temporarily use the same helper via ADB.
        src = info.get("terminal", {}).get("display_id")
        if src is None:
            yield False
            return
        foreground = self.activity().get(src)
        if src <= 0 or not foreground or foreground[0] != TERMINAL:
            raise RuntimeError("The managed VM display does not contain the expected Terminal")
        task = foreground[1]
        size = re.findall(r"size: (\d+x\d+)", self.shell("wm size -d", str(src)))
        dpi = re.findall(r"density: (\d+)", self.shell("wm density -d", str(src)))
        if not size or not dpi:
            raise RuntimeError("Cannot determine current Terminal geometry")
        geometry = size[-1] + "/" + dpi[-1]
        displays = self.displays()
        managed = None
        with secondary_display([*self.adb, "shell", "-T"], base, geometry, displays) as temporary:
            try:
                self.move(task, src, temporary)
                yield True
            finally:
                if self.activity().get(temporary) == (TERMINAL, task):
                    # A failed install may leave the original display intact.
                    def destination():
                        current = call("capability", op="computing") or {}
                        if current.get("terminal", {}).get("display_id") == src:
                            return src
                        if not current.get("runtime_ready"):
                            return None
                        result = call("capability", op="computing", action="vm_start", prepare_display=True) or {}
                        return result.get("display_id")
                    managed = until(destination, "Unable to restore managed VM display", self.timeout)
                    self.move(task, temporary, managed)
        until(lambda: (ids := self.displays()) and temporary not in ids,
              "Temporary display release unverified", self.timeout)
        if self.activity().get(managed) != (TERMINAL, task):
            raise RuntimeError("Terminal task return unverified")

    def release(self, apk, check, receipt, commit):
        with self.client() as call:
            start = self.activity().get(0)
            base, before = self.installed()
            if apk:
                with apk.open("rb") as f:
                    expected = hashlib.file_digest(f, "sha256").hexdigest()
            else:
                expected = before
            moved = False
            updated = False
            if before != expected:
                if check:
                    raise RuntimeError("Installed APK differs from the signed artifact")
                info = call("capability", op="computing")
                if info is None:
                    raise RuntimeError("Cannot inspect current VM ownership")
                with self.preserve_guest(base, info, call) as moved:
                    # Persist intent before the only mutating install. Even if ADB loses
                    # its reply, compare the installed package before inferring failure.
                    write_receipt(receipt, POCO_SOURCE=commit, POCO_EXPECTED_SHA256=expected,
                                  POCO_PREVIOUS_SHA256=before, POCO_INSTALL="install_intent")
                    try:
                        subprocess.run(self.adb + ["install", "-r", str(apk)],
                                       capture_output=True, timeout=self.timeout)
                    except subprocess.TimeoutExpired:
                        pass
                    updated = self.installed()[1] == expected
                if not updated:
                    raise RuntimeError("Install not verified. Reconcile with verify before another install.")
            package = self.shell("dumpsys package", PACKAGE)
            version = re.search(r"versionName=(\S+)", package)
            code = re.search(r"versionCode=(\d+)", package)
            if not version or not code or self.installed()[1] != expected:
                raise RuntimeError("Installed package identity changed")
            def ready():
                if "isForeground=true" not in self.shell("dumpsys activity services", SERVICE):
                    return None
                core = call("core")
                if (core and core.get("version") == version[1] and core.get("version_code") == int(code[1])
                        and core.get("listener", {}).get("state") == "RUNNING"):
                    return core
            core = until(ready, "Service and authenticated version have not converged", self.timeout)
            end = self.activity().get(0)
            write_receipt(receipt, POCO_SOURCE=commit, APK_INSTALLED_SHA256=expected,
                          POCO_VERSION=core["version"], POCO_VERSION_CODE=core["version_code"],
                          POCO_INSTALL="verified_only" if check else ("replaced" if updated else "already_installed"),
                          POCO_FOREGROUND_SERVICE="ready", POCO_AUTHENTICATED="true",
                          POCO_TERMINAL_HANDOFF="returned" if moved else "not_needed",
                          POCO_PRIMARY_SAMPLE="unchanged" if start and start == end else "unverified_or_changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path, nargs="?")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--commit", default="local")
    parser.add_argument("--config", type=Path)
    args = parser.parse_args()
    if not args.apk and not args.check:
        parser.error("Select an APK or --check")
    runtime = Path(os.getenv("POCO_RUNTIME", Path.home() / "AI-Workspace/Runtime/POCO-Agent"))
    timeout = float(os.getenv("POCO_START_TIMEOUT_SECONDS", os.getenv("DROIDPILOT_START_TIMEOUT_SECONDS", "75")))
    if args.config or (link.config_dir() / "device.serial").exists():
        target = link.paired_target(args.config)
    else:
        # Original developer entrypoint accepts the explicit ANDROID_SERIAL or
        # the single authorized device selected by adb. CI always passes --config.
        target = link.adb_output("get-serialno")
        if not target or target == "unknown":
            raise RuntimeError("Select the authorized device with ANDROID_SERIAL")
    Device(target, runtime, timeout).release(args.apk, args.check, args.receipt, args.commit)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        sys.exit(str(e))
