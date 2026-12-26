"""Exercise Xperia startup policy without a modem or an active network."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "device/testing/device-sony-pdx213/pdx213-modem.sh"


class ModemStartupTests(unittest.TestCase):
    def run_policy(self, modes, switches=("enabled:enabled", "enabled:enabled")):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "modes").write_text("\n".join(modes) + "\n")
            (folder / "switches").write_text("\n".join(switches) + "\n")
            commands = {
                "sleep": "exit 0",
                "nmcli": "head -n1 switches; sed -i '1d' switches",
                "qmicli": """
case "$*" in
    "-p -d qrtr://0 --dms-get-operating-mode")
        echo "    Mode: '$(head -n1 modes)'"
        sed -i '1d' modes ;;
    "-p -d qrtr://0 --dms-set-operating-mode=online")
        echo online >> requests ;;
    *) exit 1 ;;
esac
""",
            }
            for name, body in commands.items():
                executable = folder / name
                executable.write_text("#!/bin/sh\n" + body + "\n")
                executable.chmod(0o755)
            subprocess.run(
                ["sh", SCRIPT], check=True, cwd=folder, capture_output=True,
                env={**os.environ, "PATH": f"{work}:{os.environ['PATH']}"},
            )
            requests = folder / "requests"
            return requests.read_text().splitlines() if requests.exists() else []

    def test_recovers_stalled_shutdown_once(self):
        self.assertEqual(self.run_policy(["shutting-down", "shutting-down", "online"]), ["online"])

    def test_wait_for_modemmanager_to_finish_empty_tray_probe(self):
        modes = ["shutting-down", "shutting-down", "online"]
        missing = ["enabled:missing"]
        ready = ["enabled:enabled"] * 2
        self.assertEqual(self.run_policy(modes, missing * 10 + ready), ["online"])
        self.assertEqual(self.run_policy(modes, missing * 18 + ready), [])
        self.assertEqual(self.run_policy(modes, missing + ["disabled:missing"] + ready), [])
        self.assertEqual(self.run_policy(modes, ready[:1] + missing + ready), [])

    def test_leave_normal_and_intentional_modes_alone(self):
        for state in ("online", "offline", "low-power", "persistent-low-power", "unknown", ""):
            with self.subTest(state=state):
                self.assertEqual(self.run_policy([state]), [])
        self.assertEqual(self.run_policy(["shutting-down", "online"]), [])

    def test_respect_radio_switches_including_mid_check(self):
        for disabled in ("disabled:enabled", "enabled:disabled", "disabled:disabled", ""):
            with self.subTest(switches=disabled):
                modes = ["shutting-down", "shutting-down", "online"]
                self.assertEqual(self.run_policy(modes, [disabled]), [])
                self.assertEqual(self.run_policy(modes, ["enabled:enabled", disabled]), [])
