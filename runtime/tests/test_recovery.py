"""Recovery at a request boundary never implies dispatch or a verified UI state."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import local_virtual_backend as local
import unified_runtime as runtime
import universal_runtime as rt
import virtual_backend as vb


class RecoveryTests(unittest.TestCase):
    def test_auto_session_does_not_take_physical_app(self):
        with patch.object(vb,"physical_foreground",return_value="pkg"), \
             patch.object(vb,"adb") as adb:
            with self.assertRaisesRegex(RuntimeError,"physical display"):
                vb.choose_backend("selected","pkg")
            adb.assert_not_called()

    def test_missing_adb_can_use_embedded(self):
        with patch.object(vb, "physical_foreground", return_value="other"), \
             patch.object(vb, "adb", side_effect=FileNotFoundError), \
             patch.object(local, "available", return_value=True):
            route = vb.choose_backend("selected", "pkg")
        self.assertEqual(route["transport"], "embedded_local")
        self.assertEqual(route["backend"], "virtual")

    def test_display_replaced_before_explicit_action(self):
        original = MagicMock(did=3)
        fresh = Mock(did=5)
        receipt = {"old_display": 3, "new_display": 5, "replayed_actions": 0}
        response = io.StringIO()
        commands = '{"op":"tap","x":12,"y":24}\n{"op":"close"}\n'
        with patch.object(vb, "VirtualSession", return_value=original), \
             patch.object(vb, "preflight_recovery", return_value=(fresh, receipt)), \
             patch.object(vb, "displays", return_value={0}), \
             patch.object(sys, "stdin", io.StringIO(commands)), contextlib.redirect_stdout(response):
            runtime.serve_virtual("selected", "pkg")
        ready, result, closed = map(json.loads, response.getvalue().splitlines())
        self.assertEqual(ready["display"], 3)
        self.assertEqual(result["state"], "REOBSERVE_REQUIRED")
        self.assertFalse(result["action_dispatched"])
        self.assertEqual(result["recovery"], receipt)
        self.assertEqual(closed["display"], 5)
        original.tap.assert_not_called()
        fresh.tap.assert_not_called()

    def test_dead_helper_restarts_before_next_action(self):
        session = rt.Session()
        session.p = Mock()
        session.p.poll.return_value = 1
        with patch.object(session, "_close"), patch.object(session, "_start"), \
             patch.object(session, "_exchange", side_effect=[
                 {"data": {"pong": True}}, RuntimeError("outcome uncertain")]) as send:
            with self.assertRaisesRegex(RuntimeError, "outcome uncertain"):
                session.call("act", {"node": "test"})
        self.assertEqual([c.args[0] for c in send.call_args_list], ["ping", "act"])

    def test_failed_receipt_preserves_partial_state(self):
        data = dict(job_id="test", state="CANCELLED", next_step=1)
        response = dict(error="CANCELLED", status="PARTIAL", data=data, ok=False)
        session = rt.Session()
        session.p = Mock()
        session.p.poll.return_value = None
        session.p.stdout.readline.return_value = json.dumps(response)
        with patch.object(rt.select, "select", return_value=([session.p.stdout], [], [])):
            with self.assertRaises(rt.CommandError) as caught:
                session.call("job-status", {"job_id": "test"})
        self.assertEqual(caught.exception.status, "PARTIAL")
        self.assertEqual(caught.exception.data, data)
