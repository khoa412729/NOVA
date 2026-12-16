"""Exercise bootstrap decisions with no connection to a physical device."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nova_connect as nova


class ConnectivityTest(unittest.TestCase):
    def test_only_remote_frontend_counts(self):
        entry = "/home/node_modules/@wonderwhy-er/desktop-commander/dist/index.js"
        self.assertTrue(nova.remote_argv(["node", entry, "remote"]))
        self.assertTrue(nova.remote_argv(["node", "/x/node_modules/.bin/desktop-commander", "remote"]))
        self.assertFalse(nova.remote_argv(["node", entry]))
        self.assertFalse(nova.remote_argv(["node", entry, "--no-onboarding"]))
        self.assertFalse(nova.remote_argv(["sh", "-c", "remote"]))

    def test_connect_only_the_live_local_endpoint(self):
        st = dict(connected=True, auto_reconnect=True, endpoint="192.0.2.1:9999")
        self.assertIsNone(nova.local_target(st))
        st["local_endpoint"] = "127.0.0.1:40000"
        self.assertEqual(nova.local_target(st), "127.0.0.1:40000")
        st["local_endpoint"] = "[::1]:43001"
        self.assertEqual(nova.local_target(st), "[::1]:43001")
        self.assertIsNone(nova.local_target(dict(st, auto_reconnect=False)))
        self.assertIsNone(nova.local_target(dict(st, connected=False)))
        for value in ("bad", "127.0.0.1:0", "-h:123", "[::1]:65536"):
            self.assertIsNone(nova.local_target(dict(st, local_endpoint=value)))

    def test_connect_requires_device_readback(self):
        ok = Mock(returncode=0, stdout=b"device\n")
        failed = Mock(returncode=1, stdout=b"")
        for final, expected in [(ok, True), (failed, False)]:
            with patch.object(nova.subprocess, "run", side_effect=[failed, ok, final]) as run:
                self.assertEqual(nova.adb_ready("selected", True), expected)
                self.assertEqual(run.call_args_list[1].args[0], ["adb", "connect", "selected"])

    def test_binder_remains_visible_without_adb(self):
        def call(action, params=None):
            if action == "core":
                return dict(version="v", listener=dict(state="RUNNING"),
                            accessibility=dict(bound=True, window_available=True))
            return dict(connected=params["op"] == "embedded_shell_status")
        with patch.object(nova, "agents", return_value=[1]), patch.object(nova.subprocess, "run") as run:
            result = nova.inspect(call, repair=True)
            self.assertFalse(result["termux_adb"])
            self.assertTrue(result["embedded_shell"])
            run.assert_not_called()

    def test_restore_waits_for_binder_after_transport(self):
        phases = iter(["requested", "rearming", "refresh_requested", "verified", "verified"])
        seen = []
        def call(action, params=None):
            if action == "core":
                return dict(version="v", listener=dict(state="RUNNING"),
                            accessibility=dict(bound=True, window_available=True))
            if params["op"] == "connectivity":
                phase = next(phases) if params.get("action") != "companion" else seen[-1]
                seen.append(phase)
                return dict(autonomous=True, auto_reconnect=True, wifi=True, last_restore=phase,
                            native_adb=phase == "verified", embedded_shell=len(seen) >= 5)
            return dict(connected=True, auto_reconnect=True, local_endpoint="127.0.0.1:43210")
        with patch.object(nova, "agents", return_value=[1]), patch.object(nova.time, "sleep"), \
                patch.object(nova, "adb_ready", return_value=True):
            result = nova.inspect(call, repair=True, report=True, restore=True)
        self.assertEqual(seen, ["requested", "rearming", "refresh_requested", "verified", "verified", "verified"])
        self.assertTrue(result["termux_adb"] and result["embedded_shell"])

    def test_pause_and_duplicate_never_launch(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(nova, "launch") as launch, \
                patch.object(nova, "LOCK", Path(tmp)/"lock"), patch.object(nova, "PAUSE", Path(tmp)/"pause"):
            nova.PAUSE.touch()
            nova.supervise()
            nova.PAUSE.unlink()
            with nova.LOCK.open("a") as lock:
                nova.fcntl.flock(lock, nova.fcntl.LOCK_EX)
                nova.supervise()
            launch.assert_not_called()
