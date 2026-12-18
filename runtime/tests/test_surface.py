"""POCO surface lifecycle and true pixel geometry, independent of a running device."""
from pathlib import Path
import io
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import independent_bootstrap as boot
import local_vision as lv
import surface_display as surface
import virtual_backend as vb


class SurfaceTests(unittest.TestCase):
    def test_odd_width_png_region_keeps_colors_and_offsets(self):
        image = (7, 5, bytes(range(7 * 5 * 3)))
        data = vb.png(image)
        self.assertEqual(lv.decode(data, 1), image)
        w, h, pixels = lv.decode(data, 2)
        self.assertEqual((w, h), (4, 3))
        self.assertEqual(pixels[-3:], image[2][-3:])
        self.assertEqual(lv.crop_rgb(image, (0, 0, 1, 1)), image)

    def test_single_apk_helper_controls_are_explicit(self):
        for controls in (True, False):
            with tempfile.TemporaryDirectory() as temp:
                worker = Path(temp) / "shell"
                worker.write_text("""#!/bin/sh
case "$1" in *" touch") echo "DISPLAY_ID=5 TOUCH";; *) echo DISPLAY_ID=5;; esac
cat >/dev/null
""")
                worker.chmod(0o700)
                with surface.secondary_display([str(worker)], "/data/app/test/base.apk", "700x1200/200",
                                               {0, 3}, controls=controls) as (did, proc, ready):
                    self.assertEqual(did, 5)
                    self.assertEqual(ready, controls)
                    self.assertIsNone(proc.poll())
                self.assertEqual(proc.returncode, 0)

    def test_capture_checks_geometry_again_after_read(self):
        display = surface.SurfaceDisplay(7, 42, "app")
        data = vb.png((2, 1, bytes(6)))
        with patch.object(display, "check", side_effect=[(2, 1), (1, 2)]), \
                patch.object(surface, "shell", return_value=data):
            with self.assertRaisesRegex(RuntimeError, "geometry changed"):
                display.capture()

    def test_no_touch_packet_before_entire_gesture_validates(self):
        session = vb.VirtualSession("paired", "app", 720, 1280, sdk_controls=True)
        session.owner = Mock(touch=True)
        session.worker = Mock(stdin=io.BytesIO())
        with patch.object(session, "check"):
            with self.assertRaises(ValueError):
                session.pinch(100, 100, 900, 900)
            self.assertEqual(session.worker.stdin.getvalue(), b"")
            session.tap(10, 30)
            packets = session.worker.stdin.getvalue()
            self.assertEqual(len(packets), 64)
            self.assertEqual(packets[:2], bytes([2, 0]))
            self.assertEqual(packets[32:34], bytes([2, 1]))

    def test_bootstrap_observes_running_server_without_opening_an_activity(self):
        from contextlib import nullcontext
        replies = {"ping": {"pong": True}, "core": {"listener": {"state": "RUNNING"}}}
        with patch.object(boot, "android_client", return_value=nullcontext(replies.get)), \
                patch.object(vb, "resolve_target", return_value="paired"), \
                patch.object(vb, "VirtualSession") as virtual, patch.object(vb, "adb") as adb:
            for isolated in (True, False):
                self.assertFalse(boot.run("paired", virtual=isolated)["launched"])
            adb.assert_not_called()
            virtual.assert_not_called()

    def test_pointer_lifecycle_is_checked_before_dispatch(self):
        session = vb.VirtualSession("paired", "app", sdk_controls=True)
        session.owner = Mock(touch=True)
        session.worker = Mock(stdin=io.BytesIO())
        with patch.object(session, "check"):
            down = (0, 0, 100, 100, 0)
            for events in [[down], [down, down], [(2, 1, 105, 105, 0)], [down, (1, 1, 100, 100, 0)]]:
                with self.assertRaises(ValueError):
                    session._touch_sequence(events)
            self.assertEqual(session.worker.stdin.getvalue(), b"")

    def test_editor_readback_is_scoped_and_independent_of_ack(self):
        session = vb.VirtualSession("paired", "app")
        session.did = 9
        view_id = "app:id/field"
        def reply(op, params):
            self.assertEqual(params["display_id"], 9)
            if op == "act":
                return dict(display_id=9, performed="set_text", outcome_verified=True)
            return dict(package="app", snapshot="new", window=2,
                        geometry=dict(display_id=9,display_size=[100,200],
                                      window_bounds_verified=True,window_bounds=[0,0,100,200]),
                        nodes=[dict(view_id=view_id,enabled=True,id="e",editable=True,text="before")])
        with patch.object(session, "check"):
            with self.assertRaisesRegex(RuntimeError,"do not replay"):
                session.set_text(view_id,"before","after",reply)
