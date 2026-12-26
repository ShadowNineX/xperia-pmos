# Nura for the Sony Xperia 10 III

Build a [Nura v26.12](https://nura.eco/blog/2026/12/18/v26.12-release/) Phosh image for the **XQ-BT52** (`sony-pdx213`, Snapdragon 690 / SM6350). This is an experimental, independent port. Keep a working phone for calls.

The kernel package builds [Linux 7.4](https://www.kernel.org/) with selected Xperia drivers and board files from the [SM6350 tree](https://github.com/sm6350-mainline/linux/tree/v7.3.0-sm6350). Nura still uses the names `pmbootstrap`, `pmaports` and `postmarketos-base`. The three packages live in [device/testing](device/testing) to match Nura's [device categories](https://docs.nura.eco/pmaports/main/packaging/device-categorization.html). `testing` describes the port's support level. The build uses the stable release channel. This port requires manual kernel flashes and hasn't qualified for `community`.

## Hardware checklist

A check mark requires a test on the current image. Earlier results help identify regressions. A successful build alone leaves the hardware box open.

| Checked | Feature | Evidence or open test |
| --- | --- | --- |
| [x] | Fastboot | Unlocked XQ-BT52 detected over USB. |
| [ ] | Boot and Phosh | Check lock screen, unlock, app launch and a second boot. |
| [ ] | Display and GPU | Panel and freedreno previously worked. Check brightness and hardware rendering. |
| [ ] | Touch | In-tree S6SY761 driver. Test edges, wake and multi-touch. |
| [ ] | Internal UFS | Enabled in the Xperia tree. Verify root mount, capacity and stock partitions. |
| [ ] | microSD | Test mount, read and eject. |
| [ ] | Battery and charging | PM7250B charger and gauge included. Check temperature and charge trend. |
| [ ] | USB networking | NCM previously worked with intermittent DHCP. Test reconnect. |
| [ ] | Wi-Fi | WCN3990 previously connected. Test DHCP, DNS and reconnect after sleep. |
| [ ] | Bluetooth | Controller previously appeared. Verify pairing and playback. |
| [ ] | Modem stability | Earlier firmware restarted after about 40 seconds. Check for repeated crashes over five minutes. |
| [ ] | SIM and mobile data | Previous UIM selection timed out. Check detection, registration and data separately. |
| [ ] | SMS and calls | Untested. Include two-way call audio when testing with consent. |
| [ ] | Headphones and earpiece | WCD937x and ALSA UCM routes added. Test jack switching at low volume. |
| [ ] | Built-in and headset mics | Verify both captures and microphone selection. |
| [ ] | Loudspeaker | Conditional AW882xx support only. FS1958 is unsupported. |
| [ ] | Sensors | Verify vendor DSP files, accelerometer and proximity readings. |
| [ ] | Cameras | No working camera pipeline confirmed. |
| [ ] | Suspend and wake | Test display, network, charge and touch after wake. |

## Build from a clone

Use Linux or Ubuntu in WSL2 on x86-64. Keep the **build directory** on the Linux filesystem. The source checkout and Sony ZIP can live on Windows. The build uses a chroot, loop devices and ARM64 emulation. Allow several GB of downloads and space for two kernel source trees.

1. Download [Sony Open Devices Lena v4a](https://opendevices.sony.net/file/download/software-binaries-for-aosp-android-13-0-kernel-4-19-lena-v4a) under Sony's terms. Keep the original ZIP intact. Its Android 13 / 4.19 label describes Sony's release. This port extracts GPU, IPA and amplifier files and runs Linux 7.4.
2. Keep the phone's stock firmware partitions intact. The active slot supplies the modem, DSP, Bluetooth and vendor files. The Sony ZIP alone cannot replace a missing modem partition. See [Sony's Xperia 10 III software information](https://www.sony.de/electronics/support/mobile-phones-tablets-mobile-phones/xperia-10-iii/articles/00293761).
3. Install host tools and build. Choose a fresh directory for each source revision. Enter your own login PIN privately when pmbootstrap prompts.

```bash
sudo apt update
sudo apt install git python3 openssl sudo kpartx e2fsprogs android-sdk-libsparse-utils fastboot
git clone https://github.com/ShadowNineX/xperia-pmos.git
cd xperia-pmos
zip="$HOME/Downloads/SW_binaries_for_Xperia_Android_13_4.19_v4a_lena.zip"
build="$HOME/pdx213-build"
bash scripts/build.sh "$zip" "$build"
```

In WSL, set `zip` to `/mnt/c/Users/<Windows-user>/Downloads/SW_binaries_for_Xperia_Android_13_4.19_v4a_lena.zip`. If pmbootstrap needs direct root privileges for WSL mounts, use `sudo bash scripts/build.sh "$zip" "$build"` from the start and keep the same user for retries.

The script fetches pmbootstrap 3.13.1 and v26.12 pmaports, verifies and stages the Sony files, builds three APKs, and exports a matching `boot.img` and raw `sony-pdx213.img`. The export directory contains symlinks. Copy both files with `cp -L` before discarding the work directory. A retry in the same directory reuses the staged sources. To include edits, choose a **new** build directory.

- Set `PDX213_PREPARE_ONLY=1` to download and stage without compiling.
- Set `PDX213_SSH=1` to enable Nura's SSH service for USB debugging on a trusted test setup. SSH is off by default in this script. Change any public test PIN with `passwd` before connecting to other networks.
- Add `--aw882xx` only if the handset's actual speaker chip is confirmed as AW882xx at I²C address 0x34. Sony's board files also list FS1958 at 0x35 sharing the reset line. If you are unsure, use the standard build. Selecting an absent chip can prevent all audio from registering.

## Flash an unlocked XQ-BT52

**Flashing destroys all Android user data and replaces the current slot's boot image.** Back up first. Keep stock recovery media for the exact model and a stable USB connection. This workflow does not unlock the phone, modify verification settings, or write the other boot slot, `super`, radio firmware or calibration partitions.

Power off, hold Volume Up and connect USB for fastboot. On Windows, follow [Microsoft's USB passthrough instructions](https://learn.microsoft.com/windows/wsl/connect-usb). Run `usbipd list` and identify the Sony fastboot device (`0fce:0dde`). In administrator PowerShell run `usbipd bind --busid <BUSID>` once. Then run `usbipd attach --wsl --busid <BUSID>`. Reattach after a reconnect if needed.

```bash
# From the repository in Linux. First check images, model, unlock, slot and sizes.
sudo python3 scripts/flash.py "$build/export"
# Only after the dry run succeeds and you're ready to wipe userdata.
sudo python3 scripts/flash.py "$build/export" --erase-userdata
# After both writes succeed, with only the target attached.
sudo fastboot reboot
```

The flash helper creates a temporary sparse image and transfers it in chunks. If either transfer fails, stay in fastboot, fix the error and retry the **same pair**. To return to Android, restore matching stock firmware using Sony's supported recovery tools for your device and reinitialize userdata. Switching slots alone cannot restore Android data. Keep the bootloader unlocked while custom images are installed.

## Verify and maintain

Run `python3 -m unittest discover -s tests -v` in Linux. The two optional ALSA tests need `alsa-utils` and recent `alsa-ucm-conf` files. They use a virtual card and cannot prove that the phone makes sound.

On the phone, check `uname -r`, `systemctl --failed`, `cat /proc/asound/cards`, `alsaucm listcards` and `wpctl status`. Test audio at low volume. Watch for modem restarts for five minutes before checking SIM registration. A running Wi-Fi connection alone doesn't prove the modem is stable.

Kernel updates currently require a matched boot image. Do not mix builds or reflash userdata to perform a routine upgrade. AI agents working on the repo should read [docs/ai/README.md](docs/ai/README.md).

Keep Sony binaries, generated images, local credentials, signing keys and unredacted device logs outside Git.
