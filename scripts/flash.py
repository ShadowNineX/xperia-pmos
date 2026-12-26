#!/usr/bin/env python3
"""Check an unlocked XQ-BT52 and flash only userdata and its current boot slot."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile

from check_images import check_pair


def find_phone() -> str:
    output = subprocess.check_output(["fastboot", "devices"], text=True)
    devices = [line.split()[0] for line in output.splitlines() if line.endswith("fastboot")]
    if len(devices) != 1:
        raise ValueError("Connect exactly one fastboot device")
    return devices[0]


def getvar(serial: str, name: str) -> str:
    result = subprocess.run(
        ["fastboot", "-s", serial, "getvar", name],
        capture_output=True, text=True, timeout=15,
    )
    output = result.stdout + result.stderr
    match = re.search(rf"^{re.escape(name)}:\s*(\S+)", output, re.MULTILINE)
    if result.returncode or not match:
        raise ValueError(f"Unable to read fastboot variable {name}")
    return match.group(1)


def check_phone(serial: str, boot: Path, userdata: Path) -> str:
    if getvar(serial, "product") != "XQ-BT52" or getvar(serial, "unlocked") != "yes":
        raise ValueError("Expected an unlocked Sony Xperia 10 III XQ-BT52")
    if getvar(serial, "is-userspace") != "no":
        raise ValueError("Use bootloader fastboot mode, not Android fastbootd")
    if getvar(serial, "battery-soc-ok") != "yes":
        raise ValueError("Charge the phone before flashing")
    slot = getvar(serial, "current-slot")
    if slot not in ("a", "b"):
        raise ValueError("Unexpected active slot")
    boot_partition = f"boot_{slot}"
    for partition, image in ((boot_partition, boot), ("userdata", userdata)):
        capacity = int(getvar(serial, f"partition-size:{partition}"), 0)
        if image.stat().st_size > capacity:
            raise ValueError(f"{image.name} exceeds {partition} capacity")
    return boot_partition


def flash(serial: str, partition: str, image: Path) -> None:
    print(f"Writing {partition}", flush=True)
    command = ["fastboot", "-s", serial, "-S", "256M", "flash", partition, str(image)]
    if subprocess.run(command, timeout=900).returncode:
        raise ValueError(f"Failed to write {partition}. Stay in fastboot and inspect the error.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path, help="directory produced by build.sh")
    parser.add_argument("--erase-userdata", action="store_true", help="actually flash both images")
    args = parser.parse_args()
    boot = args.export / "boot.img"
    userdata = args.export / "sony-pdx213.img"
    try:
        check_pair(boot, userdata)
        serial = find_phone()
        partition = check_phone(serial, boot, userdata)
        print(f"Verified XQ-BT52 and images for userdata and {partition}", flush=True)
        if not args.erase_userdata:
            print("Dry run complete. No writes made.")
            return
        with tempfile.TemporaryDirectory(dir=args.export.parent) as temp:
            sparse = Path(temp) / "userdata.sparse"
            if subprocess.run(["img2simg", userdata, sparse]).returncode:
                raise ValueError("Could not convert raw ext4 to Android sparse format")
            if check_phone(serial, boot, userdata) != partition:
                raise ValueError("Active slot changed")
            flash(serial, "userdata", sparse)
            flash(serial, partition, boot)
        print("Both writes completed. Run fastboot reboot with only this phone attached.")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
