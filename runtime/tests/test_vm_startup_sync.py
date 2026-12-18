"""Execute the actual Kotlin-generated Debian ADB synchronization command."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "app/src/main/kotlin/com/mobilemcp/pro/service/VmStartup.kt"
TARGET = "192.0.2.1:45678"
OLD = "192.0.2.1:12345"


def render():
    source = SOURCE.read_text()
    body = source.split("private fun syncAdbEndpoint", 1)[1]
    command = re.search(r'val command = """(.*?)"""\.trimIndent\(\)', body, re.S).group(1)
    return command.replace("${'$'}", "$").replace("$endpoint", TARGET)


class VmStartupSyncTest(unittest.TestCase):
    def test_generated_shell(self):
        command = render()
        for shell in ("sh", "bash"):
            parsed = subprocess.run([shell, "-n", "-c", command], capture_output=True, text=True)
            self.assertEqual(parsed.returncode, 0, parsed.stderr)
            for folder in ("poco-release", "nova-release"):
                for case in ("unchanged", "rotated", "reconnect", "wrong_serial", "missing_serial"):
                    with self.subTest(shell=shell, folder=folder, case=case), tempfile.TemporaryDirectory() as root:
                        root = Path(root)
                        cfg = root / folder
                        cfg.mkdir()
                        serial = cfg / "device.serial"
                        endpoint = cfg / "device.endpoint"
                        if case != "missing_serial":
                            serial.write_text("enrolled\n")
                        prior = TARGET if case == "unchanged" else OLD
                        endpoint.write_text(prior + "\n")
                        endpoint.chmod(0o644)
                        bin_dir = root / "bin"
                        bin_dir.mkdir()
                        adb = bin_dir / "adb"
                        adb.write_text("""#!/bin/sh
if [ "$1" = connect ]; then touch "$TEST_CONNECTED"; exit 0; fi
if [ "$1" = -s ] && [ "$2" = "$TEST_TARGET" ]; then
    case "$3" in
        get-state) if [ "$TEST_CASE" != reconnect ] || [ -f "$TEST_CONNECTED" ]; then echo device; else exit 1; fi ;;
        shell) if [ "$TEST_CASE" = wrong_serial ]; then echo other; else echo enrolled; fi ;;
        *) exit 1 ;;
    esac
else exit 1
fi
""")
                        adb.chmod(0o755)
                        env = dict(os.environ, XDG_CONFIG_HOME=str(root),
                                   PATH=str(bin_dir) + ":" + os.environ["PATH"],
                                   TEST_TARGET=TARGET, TEST_CASE=case,
                                   TEST_CONNECTED=str(root / "connected"))
                        result = subprocess.run([shell, "-c", command], env=env, capture_output=True, text=True)
                        success = case not in ("wrong_serial", "missing_serial")
                        self.assertEqual(result.returncode == 0, success, result.stderr)
                        expected = TARGET if success else prior
                        self.assertEqual(endpoint.read_text(), expected + "\n")
                        self.assertEqual(endpoint.stat().st_mode & 0o777,
                                         0o600 if success and case != "unchanged" else 0o644)
                        self.assertEqual((root / "connected").exists(), case == "reconnect")
