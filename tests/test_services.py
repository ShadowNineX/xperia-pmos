"""Exercise the phone's user and USB services without a phone or host services."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


DEVICE = Path(__file__).resolve().parents[1] / "device/testing/device-sony-pdx213"


class ServiceTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.env = {**os.environ, "PATH": f"{self.root}:{os.environ['PATH']}"}

    def stub(self, name, body):
        command = self.root / name
        command.write_text("#!/bin/sh\n" + body + "\n")
        command.chmod(0o755)

    def test_only_new_receiver_sinks_are_reopened(self):
        self.stub("pactl", """
case "$1" in
    list)
        echo '1 alsa_output.platform-sound.HiFi__Speaker__sink driver'
        echo '2 bluez_output.headset driver'
        if test -f switched; then
            echo '3 alsa_output.platform-sound.HiFi__Speaker3__sink driver'
            echo '4 alsa_output.platform-sound.Voice_Call__Earpiece__sink driver'
        fi ;;
    subscribe)
        touch switched
        echo "Event 'new' on sink #1"
        echo "Event 'new' on sink #2"
        echo "Event 'new' on sink #3"
        echo "Event 'change' on sink #3"
        echo "Event 'new' on source #4"
        echo "Event 'new' on sink #4"
        echo "Event 'remove' on sink #4" ;;
    suspend-sink) echo "$2 $3" >> requests ;;
    *) exit 1 ;;
esac
""")
        subprocess.run(["sh", DEVICE / "pdx213-audio.sh"], cwd=self.root, env=self.env,
                       check=True, timeout=5)
        self.assertEqual((self.root / "requests").read_text().splitlines(),
                         ["3 1", "3 0", "4 1", "4 0"])

    def test_sensor_proxy_restarts_after_the_first_reading(self):
        self.stub("sleep", "exit 0")
        self.stub("timeout", 'shift; exec "$@"')
        self.stub("systemctl", 'echo "$*" >> calls')
        self.stub("ssccli", """
echo x >> attempts
[ "$(wc -l < attempts)" -ge "$READY" ] || exit 0
echo 'Accelerometer sensor measurement: X=0.1 Y=0.4 Z=9.8'
""")
        for ready, code, attempts, calls in (
            (3, 0, 3, ["--no-block restart iio-sensor-proxy.service"]),
            (9, 1, 4, []),
        ):
            with self.subTest(ready=ready):
                for name in ("attempts", "calls"):
                    (self.root / name).write_text("")
                result = subprocess.run(["sh", DEVICE / "pdx213-sensors-ready.sh", "4"],
                                        cwd=self.root, env={**self.env, "READY": str(ready)},
                                        capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, code)
                self.assertEqual(len((self.root / "attempts").read_text().splitlines()), attempts)
                self.assertEqual((self.root / "calls").read_text().splitlines(), calls)

    def test_composite_console_keeps_the_primary_function(self):
        self.stub("modprobe", 'test "$1" = usb_f_acm')
        self.stub("systemctl", 'echo "$*" >> calls')
        script = (DEVICE / "pdx213-usb-serial.sh").read_text()
        script = script.replace("/sys/kernel/config/usb_gadget", str(self.root))
        script = script.replace("/etc/pdx213-use-nura-usb", str(self.root / "opt-out"))

        def run(mode):
            subprocess.run(["sh", "-c", script, "console", mode], env=self.env,
                           cwd=self.root, check=True, timeout=5)

        for mode, primary, controller in (
            ("developer", "ncm.usb0", "a600000.usb"),
            ("tethering", "ncm.usb0", "a600000.usb"),
            ("mtp", "ffs.mtp", ""),
        ):
            with self.subTest(mode=mode):
                gadget = self.root / f"usb-signaller-{mode}"
                configuration = gadget / "configs/c.1"
                configuration.mkdir(parents=True)
                (gadget / "strings/0x409").mkdir(parents=True)
                function = gadget / "functions" / primary
                function.mkdir(parents=True)
                (configuration / primary).symlink_to(function)
                (gadget / "UDC").write_text(controller)
                service = f"usb-signaller-{mode}-mode"
                run(service)
                run(service)
                self.assertEqual((gadget / "UDC").read_text().strip(), controller)
                self.assertTrue((configuration / primary).samefile(function))
                self.assertTrue((configuration / "acm.usb0").samefile(gadget / "functions/acm.usb0"))
                self.assertIn("start serial-getty@ttyGS0.service", (gadget / "calls").read_text())

        initramfs = self.root / "g1/functions/ncm.usb0"
        initramfs.mkdir(parents=True)
        (initramfs / "ifname").write_text("usb0\n")
        (self.root / "g1/UDC").write_text("a600000.usb")
        # A failed flush must not keep the initramfs gadget bound.
        self.stub("ip", 'echo "$*" >> ip-calls; exit 1')
        run("prepare")
        run("prepare")
        self.assertEqual((self.root / "g1/UDC").read_text().strip(), "")
        self.assertEqual((self.root / "ip-calls").read_text(), "addr flush dev usb0\n")

        (self.root / "opt-out").touch()
        run("usb-signaller-developer-mode")
        self.assertEqual(len((self.root / "usb-signaller-developer/calls").read_text().splitlines()), 2)
