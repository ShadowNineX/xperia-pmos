#!/usr/bin/env python3
"""Check a Nura boot image against a single ext4 userdata image before flashing."""

import argparse
from pathlib import Path
import struct
import subprocess
import uuid
import zlib


PAGE = 4096
BOOT_LIMIT = 96 * 1024 * 1024
FDT_MAGIC = b"\xd0\x0d\xfe\xed"


def ext4_uuid(image: Path) -> uuid.UUID:
    with image.open("rb") as stream:
        stream.seek(1024)
        superblock = stream.read(1024)
    if superblock[56:58] != b"\x53\xef":
        raise ValueError("Expected raw ext4 at offset zero. Use --single-partition --no-sparse.")
    blocks = struct.unpack_from("<I", superblock, 4)[0]
    block_shift = struct.unpack_from("<I", superblock, 24)[0]
    if block_shift != 2 or not blocks or blocks * 4096 > image.stat().st_size:
        raise ValueError("Truncated filesystem or unexpected ext4 block size")
    return uuid.UUID(bytes=superblock[104:120])


def check_kernel(payload: bytes) -> None:
    # Let gzip tell us where the compressed stream ends, then check the DTB.
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        image = decoder.decompress(payload, 128 * 1024 * 1024)
    except zlib.error as error:
        raise ValueError("Invalid compressed kernel") from error
    if not decoder.eof or image[56:60] != b"ARM\x64":
        raise ValueError("Expected a complete gzipped arm64 Image")
    dtb = decoder.unused_data
    if not dtb.startswith(FDT_MAGIC) or len(dtb) < 40:
        raise ValueError("Missing appended device tree")
    size = struct.unpack_from(">I", dtb, 4)[0]
    if size != len(dtb) or b"sony,pdx213\0" not in dtb:
        raise ValueError("Wrong or incomplete Xperia device tree")


def check_boot(boot: Path, root: uuid.UUID) -> None:
    if boot.stat().st_size > BOOT_LIMIT:
        raise ValueError("Image exceeds the Xperia boot partition")
    data = boot.read_bytes()
    if len(data) < PAGE or data[:8] != b"ANDROID!":
        raise ValueError("Invalid Android boot image")
    kernel_size, kernel_addr, ramdisk_size, ramdisk_addr = struct.unpack_from("<4I", data, 8)
    second_size, _, tags_addr, page_size, version = struct.unpack_from("<5I", data, 24)
    if version != 0 or page_size != PAGE or second_size:
        raise ValueError("Expected header v0, 4096-byte pages and no second stage")
    if (kernel_addr, ramdisk_addr, tags_addr) != (0x8000, 0x1000000, 0x100):
        raise ValueError("Unexpected kernel, ramdisk or tags load address")
    kernel_end = PAGE + kernel_size
    ramdisk_start = (kernel_end + PAGE - 1) // PAGE * PAGE
    if not ramdisk_size or ramdisk_start + ramdisk_size > len(data):
        raise ValueError("Missing or incomplete initramfs")
    check_kernel(data[PAGE:kernel_end])

    command = data[64:576].rstrip(b"\0") + data[608:1632].rstrip(b"\0")
    roots = []
    for option in command.decode("ascii").split():
        name, _, value = option.partition("=")
        if name in ("pmos.root_uuid", "pmos_root_uuid"):
            roots.append(uuid.UUID(value))
        if name in ("pmos.boot_uuid", "pmos_boot_uuid") and value and uuid.UUID(value) != root:
            raise ValueError("Boot image expects a separate boot filesystem")
    if roots != [root] or not root.int:
        raise ValueError("Boot command line and ext4 root UUID do not match")


def check_pair(boot: Path, userdata: Path) -> uuid.UUID:
    root = ext4_uuid(userdata)
    check_boot(boot, root)
    subprocess.run(["e2fsck", "-fn", userdata], check=True)
    # A stale boot.img can share a UUID after rebuilding just the kernel.
    embedded = subprocess.check_output(["debugfs", "-R", "cat /boot/boot.img", userdata])
    if embedded != boot.read_bytes():
        raise ValueError("Exported image differs from /boot/boot.img in userdata")
    return root


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boot", type=Path)
    parser.add_argument("userdata", type=Path)
    args = parser.parse_args()
    try:
        root = check_pair(args.boot, args.userdata)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.error(str(error))
    print(f"Xperia boot header, kernel, DTB and root UUID verified ({root})")


if __name__ == "__main__":
    main()
