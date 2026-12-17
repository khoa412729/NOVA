"""Read-only chain checks and a real app workflow. Invoke from the remote session."""
import argparse
import subprocess
from pathlib import Path

from device_production import run
from universal_runtime import Session
import nova_connect as nova


def verify(previous_boot, embedded):
    with Session() as session:
        status = nova.inspect(session.call)  # No local repair, including ADB connect.
        assert len(nova.agents()) == 1
        assert status["rdc_process"] and status["listener"] == "RUNNING"
        assert status["accessibility"] and status["window"]
        state = session.call("capability", {"op": "connectivity"})
        if previous_boot is not None:
            assert state["boot_count"] > previous_boot
            assert state["bootstrap_event"] == "boot"
        assert state["rdc_process_seen"] and state["companion_age_ms"] >= 0
        assert state["embedded_shell"] and status["embedded_shell"]
        target = nova.local_target(session.call("capability", {"op": "adb_status"}))
        if not embedded:
            assert state["termux_adb_seen"] and status["termux_adb"] and target
            assert session.call("capability", {"op": "adb_probe"})["outcome_verified"]
        assert session.call("capability", {"op": "embedded_shell_probe"})["outcome_verified"]
        uid = subprocess.check_output(["node", str(Path(nova.BASE) / "droidpilot-terminal.cjs"),
                                       "-c", "id -u"], stdin=subprocess.DEVNULL, timeout=20, text=True)
        assert uid.strip() == "2000"
        print(status, "boot", state["boot_count"], "event", state["bootstrap_event"],
              "last companion report ms", state["companion_age_ms"])
    run(target if not embedded else "embedded", embedded)
    print("Verified remote workflow")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--previous-boot", type=int)
    parser.add_argument("--embedded", action="store_true")
    args = parser.parse_args()
    verify(args.previous_boot, args.embedded)
