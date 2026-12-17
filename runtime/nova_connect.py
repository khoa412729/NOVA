#!/data/data/com.termux/files/usr/bin/python
"""Termux:Boot and widget entrypoint for the installed Desktop Commander client."""
import argparse
import fcntl
import ipaddress
import json
import os
import secrets
from pathlib import Path
import shutil
import subprocess
import sys
import time

HOME = Path.home()
BASE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("NOVA_RDC_HOME", HOME / "poco-workspace/desktop-commander-runtime"))
PACKAGE = "@wonderwhy-er/desktop-commander"
PAUSE = ROOT / "paused"
LOCK = ROOT / "launch.lock"
LOG = ROOT / "lifecycle.log"


def record(event):
    if LOG.is_file() and LOG.stat().st_size > 256 * 1024:
        LOG.replace(LOG.with_suffix(".previous"))
    with LOG.open("a") as f:
        print(time.strftime("%Y-%m-%dT%H:%M:%S%z"), event, file=f)


def remote_argv(args):
    # A local MCP worker may have the same index.js but no remote subcommand.
    if len(args) < 3 or args[2] != "remote":
        return False
    return args[1].endswith(("/node_modules/.bin/desktop-commander",
                             "/" + PACKAGE + "/dist/index.js"))


def agents():
    found = []
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            args = (proc / "cmdline").read_bytes().decode(errors="replace").split("\0")
            if remote_argv(args):
                found.append(int(proc.name))
        except OSError:
            continue
    return found


def client():
    package = ROOT / "node_modules" / PACKAGE
    manifest = json.loads((package / "package.json").read_text())
    entry = package / manifest["bin"]["desktop-commander"]
    if manifest["name"] != PACKAGE or not entry.is_file():
        raise RuntimeError("Desktop Commander installation unavailable")
    return [shutil.which("node") or "node", str(entry), "remote"]


def launch():
    env = dict(os.environ)
    shim = HOME / "AI-Workspace/Environments/rdc-launcher/hostname.cjs"
    if shim.is_file():
        env["NODE_OPTIONS"] = (env.get("NODE_OPTIONS", "") + " --require=" + str(shim)).strip()
    return subprocess.Popen(client(), cwd=HOME, env=env, start_new_session=True,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def local_target(status):
    # Only a locally resolved native endpoint is eligible for companion auto-connect.
    endpoint = status.get("local_endpoint")
    if not status.get("connected") or not status.get("auto_reconnect") or not endpoint:
        return None
    host, _, port = endpoint.rpartition(":")
    try:
        address = ipaddress.ip_address(host.strip("[]"))
        if not port.isdecimal() or not 1 <= int(port) <= 65535:
            return None
    except ValueError:
        return None
    return f"[{address}]:{port}" if address.version == 6 else f"{address}:{port}"


def adb_ready(target, connect=False):
    if not target:
        return False

    def state():
        check = subprocess.run(["adb", "-s", target, "get-state"], capture_output=True, timeout=4)
        return check.returncode == 0 and check.stdout.strip() == b"device"

    try:
        if state():
            return True
        if connect:
            subprocess.run(["adb", "connect", target], capture_output=True, timeout=8)
            return state()
    except (OSError, subprocess.TimeoutExpired):
        return False
    return False


def inspect(call, *, repair=False, report=False, restore=False):
    core = call("core")
    def cap(op, **params):
        return call("capability", dict(op=op, **params))
    if restore:
        request = cap("connectivity", action="restore")
        # Allow two discovery windows and the intervening Android recovery tick.
        until = time.monotonic() + 45
        while (request["autonomous"] and request["wifi"] and request["auto_reconnect"]
               and request["last_restore"] not in ("denied", "rejected", "off", "disconnected")
               and not (request["native_adb"] and request["embedded_shell"]) and time.monotonic() < until):
            time.sleep(.5)
            request = cap("connectivity")
    adb = cap("adb_status")
    local = adb_ready(local_target(adb), connect=repair)
    remote = bool(agents())
    state = (cap("connectivity", action="companion", rdc_process=remote, termux_adb=local)
             if report else cap("connectivity"))
    shell = cap("embedded_shell_status")["connected"]
    access = core["accessibility"]
    result = dict(rdc_process=remote, nova=core["version"], listener=core["listener"]["state"],
                  accessibility=access["bound"], window=access["window_available"],
                  wireless_adb=adb["connected"], termux_adb=local, embedded_shell=shell)
    for key in ("autonomous", "wifi", "wireless_debugging", "last_restore", "restore_pending"):
        if key in state:
            result[key] = state[key]
    return result


def check(repair=False, restore=False):
    from universal_runtime import Session
    try:
        with Session() as s:
            return inspect(s.call, repair=repair, report=repair, restore=restore)
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        return dict(rdc_process=bool(agents()), nova=None, error=type(e).__name__)


def status():
    d = check()
    def mark(key):
        return "chưa rõ" if key not in d else "có" if d[key] else "không"
    lines = [f"RDC đang chạy: {mark('rdc_process')}", "Nova: " + (d.get("nova") or "chưa kết nối"),
             f"Accessibility: {mark('accessibility')} · Cửa sổ: {mark('window')}",
             f"ADB trong Nova: {mark('wireless_adb')} · Termux: {mark('termux_adb')}",
             f"Embedded Shell: {mark('embedded_shell')}",
             f"Wi-Fi: {mark('wifi')} · Wireless Debugging: {mark('wireless_debugging')}",
             f"Tự kết nối: {mark('autonomous')} · Đang khôi phục: {mark('restore_pending')}"]
    try:
        b = json.loads(subprocess.check_output(["termux-battery-status"], text=True, timeout=4))
        lines.append(f"Pin: {b['percentage']}% | {b['temperature']} °C")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        pass
    return "\n".join(lines)


def supervise():
    with LOCK.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        if PAUSE.exists():
            return
        client()
        child = None
        started = 0
        delay = 1
        next_start = next_check = 0
        previous = None
        record("supervisor started")
        while not PAUSE.exists():
            now = time.monotonic()
            if child is not None and child.poll() is not None:
                if now - started >= 60:
                    delay = 1
                record(f"remote exit {child.returncode}, retry in {delay}s")
                child = None
                next_start = now + delay
                delay = min(delay * 2, 60)
            if child is None and now >= next_start and not agents():
                try:
                    child = launch()
                    started = now
                    record("remote launched")
                except OSError as err:
                    next_start = now + delay
                    delay = min(delay * 2, 60)
                    record("launch " + type(err).__name__)
            if now >= next_check:
                try:
                    state = check(repair=True)
                    if state != previous:
                        record(json.dumps(state, sort_keys=True))
                        previous = state
                    ready = state.get("termux_adb") and state.get("embedded_shell")
                    next_check = time.monotonic() + (60 if ready else 15)
                except Exception as err:
                    record("health " + type(err).__name__)
                    next_check = time.monotonic() + 30
            time.sleep(2)
        if child is not None and child.poll() is None:
            child.terminate()
        record("supervisor paused")


def schedule(enable):
    job = ROOT / "scheduler.id"
    if not enable and not job.exists():
        return
    if not job.exists():
        job.write_text(str(1 + secrets.randbelow(2147483646)))
    key = str(int(job.read_text()))
    cmd = ["termux-job-scheduler", "--job-id", key]
    if enable:
        cmd += ["--script", str(HOME / ".termux/boot/desktop-commander.sh"),
                "--period-ms", str(15 * 60 * 1000), "--persisted", "true",
                "--network", "none", "--battery-not-low", "false"]
    else:
        cmd += ["--cancel"]
    subprocess.run(cmd, check=True, timeout=20)
    if not enable:
        job.unlink()
    print("Termux scheduler request", key, "enabled" if enable else "cancelled")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", nargs="?", default="status",
                        choices=("supervise", "status", "ensure", "restore", "start", "pause", "panel",
                                 "schedule", "unschedule"))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--rdc-running", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    if args.rdc_running:
        return int(not agents())
    if args.check:
        client()
        print("Desktop Commander installed", "running" if agents() else "stopped")
    elif args.action in ("schedule", "unschedule"):
        schedule(args.action == "schedule")
    elif args.action == "supervise":
        supervise()
    elif args.action == "start":
        PAUSE.unlink(missing_ok=True)
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "supervise"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    elif args.action == "pause":
        PAUSE.touch()
    elif args.action == "panel":
        print(status())
    else:
        result = check(repair=args.action in ("ensure", "restore"), restore=args.action == "restore")
        print(json.dumps(result, ensure_ascii=False))
        if args.action == "restore":
            return int(not all(result.get(key) for key in ("wireless_adb", "termux_adb", "embedded_shell")))
        return int(not result.get("nova"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
