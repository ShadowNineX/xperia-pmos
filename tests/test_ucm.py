"""Exercise the real ALSA UCM parser with a virtual card and both amp states."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


PROFILE = Path(__file__).resolve().parents[1] / "device/testing/device-sony-pdx213"
UCM = Path(os.environ.get("ALSA_CONFIG_UCM2", "/usr/share/alsa/ucm2"))


@unittest.skipUnless(shutil.which("alsaucm"), "install alsa-utils for UCM tests")
@unittest.skipUnless((UCM / "codecs/wcd937x").is_dir(), "requires WCD937x UCM fragments")
class AudioProfileTests(unittest.TestCase):
    def parse(self, amplifier: bool) -> str:
        # The virtual card has no hardware ID or controls. Substitute only
        # these two inputs while leaving includes, routes and priorities intact.
        hifi = (PROFILE / "HiFi.conf").read_text().replace("${CardId}", "0")
        hifi = hifi.replace("Type ControlExists", "Type String")
        hifi = hifi.replace(
            "Control \"name='aw882xx_pa_switch'\"",
            f'String1 "True" String2 "{amplifier}"',
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path in ("ucm.conf", "lib", "common", "codecs"):
                (root / path).symlink_to(UCM / path)
            (root / "conf.virt.d").mkdir()
            (root / "Sony/pdx213").mkdir(parents=True)
            shutil.copyfile(PROFILE / "pdx213.conf", root / "conf.virt.d/Pdx213.conf")
            (root / "Sony/pdx213/HiFi.conf").write_text(hifi)
            result = subprocess.run(
                ["alsaucm", "-c", "Pdx213", "dump", "text"],
                env={**os.environ, "ALSA_CONFIG_UCM2": directory},
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout

    def test_base_profile(self):
        profile = self.parse(False)
        for device in ("Headphones", "Earpiece", "Mic1", "Mic2"):
            self.assertIn(f"Device.{device} ", profile)
        self.assertNotIn("Device.Speaker ", profile)

    def test_amplifier_profile(self):
        self.assertIn("Device.Speaker ", self.parse(True))
