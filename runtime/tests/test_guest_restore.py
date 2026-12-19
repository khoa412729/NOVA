"""Guest-requested Wireless debugging restore: the signer and the actual Kotlin-generated shell."""
import os
import re
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import poco_connect as pc

SOURCE = Path(__file__).resolve().parents[2] / "app/src/main/kotlin/com/mobilemcp/pro/service/GuestAdbRestore.kt"
TOKEN = "ab" * 32
RID = "0123456789abcdef0123456789abcdef"
CREATED = 1797655200
# Shared with GuestAdbRestoreTest.kt; checked against openssl dgst -sha256 -hmac.
VECTOR = "9eaeca418737827d0e25462e666e38adc3b12144e394f7a1ee6e30e1343c3a29"


def scripts():
    """Render the claim and acknowledgement commands as GuestAdbRestore composes them."""
    blocks = [textwrap.dedent(b).strip("\n").replace("${'$'}", "$")
              for b in re.findall(r'(?:=|\+) """(.*?)"""\.trimIndent\(\)', SOURCE.read_text(), re.S)]
    config, claim, ack = blocks
    claim = "set -eu\n" + config + "\n" + claim
    return claim, lambda rid, result: "set -eu\n" + config + "\n" + ack.replace("$id", rid).replace("$result", result)


def run(shell, script, home, folder):
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"))
    return subprocess.run([shell, "-c", script], capture_output=True, text=True, env=env, timeout=10)


class GuestRestoreTest(unittest.TestCase):
    def test_signer_matches_android(self):
        self.assertEqual(pc.restore_mac(TOKEN, RID, CREATED), VECTOR)

    def test_generated_claim_and_ack(self):
        claim, ack = scripts()
        for shell in ("sh", "bash"):
            for script in (claim, ack(RID, "requested")):
                parsed = subprocess.run([shell, "-n", "-c", script], capture_output=True, text=True)
                self.assertEqual(parsed.returncode, 0, parsed.stderr)
            for folder in ("poco-release", "nova-release"):
                with self.subTest(shell=shell, folder=folder), tempfile.TemporaryDirectory() as home:
                    home = Path(home)
                    cfg = home / ".config" / folder
                    cfg.mkdir(parents=True)
                    self.assertEqual(run(shell, claim, home, folder).returncode, 3)
                    (cfg / "adb-restore.request").write_text(f"{RID} {CREATED} {VECTOR}\n")
                    out = run(shell, claim, home, folder)
                    self.assertEqual(out.returncode, 0, out.stderr)
                    rid, created, now, mac = out.stdout.split()
                    self.assertEqual((rid, int(created), mac), (RID, CREATED, VECTOR))
                    self.assertTrue(now.isdigit())
                    # Consumed exactly once; nothing claimed is left behind.
                    self.assertEqual(sorted(p.name for p in cfg.iterdir()), [])
                    self.assertEqual(run(shell, claim, home, folder).returncode, 3)
                    # A symlinked request is never followed or consumed.
                    outside = home / "outside"
                    outside.write_text(f"{RID} {CREATED} {VECTOR}\n")
                    (cfg / "adb-restore.request").symlink_to(outside)
                    self.assertEqual(run(shell, claim, home, folder).returncode, 3)
                    self.assertTrue(outside.is_file())
                    (cfg / "adb-restore.request").unlink()
                    # Reads are bounded to one line of at most 256 bytes.
                    (cfg / "adb-restore.request").write_text("f" * 5000 + "\nsecond line\n")
                    out = run(shell, claim, home, folder)
                    self.assertEqual((out.returncode, len(out.stdout.split()[0])), (0, 256))
                    # A malformed request is consumed too, and fails to parse on Android.
                    (cfg / "adb-restore.request").write_text("garbage\n")
                    out = run(shell, claim, home, folder)
                    self.assertEqual((out.returncode, out.stdout.split()[0]), (0, "garbage"))
                    self.assertEqual(run(shell, ack(RID, "requested"), home, folder).returncode, 0)
                    written = cfg / "adb-restore.ack"
                    self.assertEqual(stat.S_IMODE(written.stat().st_mode), 0o600)
                    fields = pc.read_ack(cfg)
                    self.assertEqual((fields["id"], fields["result"]), (RID, "requested"))
                    self.assertEqual(sorted(p.name for p in cfg.iterdir()), ["adb-restore.ack"])

    def test_request_restore_end_to_end_with_simulated_poco(self):
        claim, ack = scripts()
        with tempfile.TemporaryDirectory() as home:
            home = Path(home)
            cfg = home / ".config" / "poco-release"
            cfg.mkdir(parents=True)
            (cfg / "device.serial").write_text("enrolled\n")
            (cfg / "device.endpoint").write_text("192.0.2.1:40000\n")
            state = {"connected": False, "verdicts": []}

            def poco_tick(_):
                # What GuestAdbRestore.observe does on its next guest tick.
                if state["verdicts"]:
                    state["connected"] = True
                    return
                out = run("sh", claim, home, "poco-release").stdout.split()
                good = out[3] == pc.restore_mac(TOKEN, out[0], int(out[1]))
                verdict = "requested" if good and 0 <= int(out[2]) - int(out[1]) <= 120 else "unauthenticated"
                state["verdicts"].append(verdict)
                run("sh", ack(out[0], verdict), home, "poco-release")

            with patch.object(pc, "connected_devices", lambda: ["192.0.2.1:41000"] if state["connected"] else []), \
                 patch.object(pc, "matched", lambda target, serial: state["connected"] and serial == "enrolled"), \
                 patch.object(pc, "adb_output", lambda *a, **k: ""):
                result = pc.request_restore(cfg, TOKEN, timeout=10, sleep=poco_tick)
                self.assertEqual(result["state"], "CONNECTED")
                self.assertEqual(state["verdicts"], ["requested"])
                self.assertEqual(pc.request_restore(cfg, TOKEN, timeout=1, sleep=poco_tick)["state"], "ALREADY_CONNECTED")
            self.assertFalse((cfg / "adb-restore.request").exists())


if __name__ == "__main__":
    unittest.main()
