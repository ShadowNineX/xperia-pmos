"""Offline tests. No phone, network or Sony files required."""

import gzip
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import check_images
import flash
import prepare


class TemporaryFiles(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)


class ImageTests(TemporaryFiles):
    def setUp(self):
        super().setUp()
        self.root_id = uuid.uuid4()
        self.root = self.work / "sony-pdx213.img"
        filesystem = bytearray(4096)
        struct.pack_into("<I", filesystem, 1024 + 4, 1)
        struct.pack_into("<I", filesystem, 1024 + 24, 2)
        filesystem[1080:1082] = b"\x53\xef"
        filesystem[1128:1144] = self.root_id.bytes
        self.root.write_bytes(filesystem)

        self.boot = self.work / "boot.img"
        self.header = bytearray(4096)
        self.header[:8] = b"ANDROID!"
        command = f"pmos.root_uuid={self.root_id}".encode()
        self.header[64:576] = b" " * 512
        self.header[608:608 + len(command)] = command
        tree = check_images.FDT_MAGIC + struct.pack(">I", 52) + bytes(32) + b"sony,pdx213\0"
        self.kernel = gzip.compress(bytes(56) + b"ARM\x64") + tree
        struct.pack_into("<8I", self.header, 8, len(self.kernel), 0x8000, 4,
                         0x1000000, 0, 0, 0x100, 4096)
        self.write_boot()

    def write_boot(self):
        self.boot.write_bytes(self.header + self.kernel.ljust(4096, b"\0") + b"init")

    def test_extended_command_line(self):
        root = check_images.ext4_uuid(self.root)
        self.assertEqual(root, self.root_id)
        check_images.check_boot(self.boot, root)

    def test_unrelated_root(self):
        with self.assertRaisesRegex(ValueError, "UUID"):
            check_images.check_boot(self.boot, uuid.uuid4())

    def test_stale_kernel_with_matching_uuid(self):
        with patch("subprocess.run"), patch("subprocess.check_output", return_value=b"old"):
            with self.assertRaisesRegex(ValueError, "differs"):
                check_images.check_pair(self.boot, self.root)

    def test_wrong_board(self):
        self.kernel = self.kernel.replace(b"pdx213", b"pdx215")
        self.write_boot()
        with self.assertRaisesRegex(ValueError, "device tree"):
            check_images.check_boot(self.boot, self.root_id)

    def test_truncated_images(self):
        self.root.write_bytes(self.root.read_bytes()[:2048])
        with self.assertRaises(ValueError):
            check_images.ext4_uuid(self.root)
        self.boot.write_bytes(self.boot.read_bytes()[:-1])
        with self.assertRaises(ValueError):
            check_images.check_boot(self.boot, self.root_id)

    def test_flash_guards(self):
        values = {
            "product": "XQ-BT52", "unlocked": "yes", "current-slot": "b",
            "is-userspace": "no", "battery-soc-ok": "yes",
            "partition-size:boot_b": "0x6000000", "partition-size:userdata": "0x100000",
        }
        with patch.object(flash, "getvar", side_effect=lambda device, key: values[key]):
            self.assertEqual(flash.check_phone("test", self.boot, self.root), "boot_b")
            for key, bad in (
                ("current-slot", "c"),
                ("unlocked", "no"),
                ("product", "other"),
                ("partition-size:userdata", "4"),
                ("is-userspace", "yes"),
                ("battery-soc-ok", "no"),
            ):
                with self.subTest(key=key), patch.dict(values, {key: bad}):
                    with self.assertRaises(ValueError):
                        flash.check_phone("test", self.boot, self.root)


class FirmwareTests(TemporaryFiles):
    def test_invalid_archive(self):
        archive = self.work / "wrong.zip"
        archive.write_bytes(b"not Sony firmware")
        with self.assertRaisesRegex(ValueError, "v4a"):
            prepare.extract_firmware(archive, self.work)

    def test_reproducible_archive(self):
        for name in prepare.FILES:
            (self.work / name).write_bytes(name.encode())
        original = prepare.make_tar(self.work).read_bytes()
        for name in prepare.FILES:
            (self.work / name).touch()
        self.assertEqual(prepare.make_tar(self.work).read_bytes(), original)

    def test_firmware_loader(self):
        helper = prepare.PACKAGES / "device-sony-pdx213/pdx213-firmware.sh"
        for slot in ("a", "b"):
            with self.subTest(slot=slot):
                base = self.work / slot
                target = base / "target"
                target.mkdir(parents=True)
                for name in ("adsp", "cdsp", "modem", "wlanmdsp"):
                    (target / f"{name}.mbn").touch()
                configs = base / f"mnt/modem_{slot}/image/modem_pr/mcfg/configs"
                configs.mkdir(parents=True)
                board = target / "qcom/sm6350/sony/pdx213"
                if slot == "a":
                    board.parent.mkdir(parents=True)
                    board.symlink_to(target)
                for _ in range(2):
                    result = subprocess.run(["sh", helper, base], check=True, capture_output=True)
                    self.assertEqual(result.stderr, b"")
                    self.assertTrue((board / "modem_pr/mcfg/configs").samefile(configs))

    def test_recipe_checksums(self):
        for name in prepare.PACKAGE_NAMES:
            package = prepare.PACKAGES / name
            recipe = (package / "APKBUILD").read_text()
            for source in package.iterdir():
                if source.name != "APKBUILD":
                    digest = hashlib.sha512(source.read_bytes()).hexdigest()
                    self.assertIn(f"{digest}  {source.name}", recipe.splitlines())


if __name__ == "__main__":
    unittest.main()
