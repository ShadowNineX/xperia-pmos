# Nura for the Sony Xperia 10 III

> **Experimental.** The unlocked XQ-BT52 on baseband `62.2.A.0.533` boots Linux 7.4 from slot A, mounts internal storage and starts systemd. The initial development build restarted during startup. Check the current hardware results below before flashing. Keep another phone for calls.

Build a [Nura v26.12](https://nura.eco/blog/2026/12/18/v26.12-release/) Phosh image for the **XQ-BT52** (`sony-pdx213`, Snapdragon 690 / SM6350). This is an independent port.

The kernel package builds [Linux 7.4](https://www.kernel.org/) with selected Xperia drivers and board files from the [SM6350 tree](https://github.com/sm6350-mainline/linux/tree/v7.3.0-sm6350). Nura still uses the names `pmbootstrap`, `pmaports` and `postmarketos-base`. The three packages live in [device/testing](device/testing) to match Nura's [device categories](https://docs.nura.eco/pmaports/main/packaging/device-categorization.html). `testing` describes the port's support level. The build uses the stable release channel. This port requires manual kernel flashes and hasn't qualified for `community`.

## Hardware checklist

A check mark requires a test on the current image. Earlier results help identify regressions. A successful build alone leaves the hardware box open.

| Checked | Feature | Evidence or open test |
| --- | --- | --- |
| [x] | Fastboot | Unlocked XQ-BT52 detected over USB. |
| [x] | Fastboot transfers | Verified writes to userdata and the slot A boot set. |
| [x] | Linux startup | A signed Lena boot set passed the Sony warning. The phone journal records Linux 7.4 and systemd. |
| [ ] | Stable boot | Verify at least five minutes of uptime and a second clean start. |
| [ ] | Phosh | Check lock screen, unlock, app launch and a second boot. |
| [ ] | Display and GPU | Panel and freedreno previously worked. Check brightness and hardware rendering. |
| [ ] | Touch | In-tree S6SY761 driver. Test edges, wake and multi-touch. |
| [x] | Internal UFS | Linux mounted the correct ext4 userdata UUID read-write on the phone. Automatic growth to full capacity still needs attention. |
| [ ] | microSD | Test mount, read and eject. |
| [ ] | Battery and charging | PM7250B charger and gauge included. Check temperature and charge trend. |
| [ ] | USB serial | Development image only. Check the authenticated prompt after the early USB network device disappears. |
| [ ] | USB networking | Test Nura's regular USB profile separately. |
| [ ] | Wi-Fi | WCN3990 previously connected. Test DHCP, DNS and reconnect after sleep. |
| [ ] | Bluetooth | Controller previously appeared. Verify pairing and playback. |
| [ ] | Modem stability | The ARM64 Sony TA service is packaged. Check for watchdog restarts over five minutes. |
| [ ] | SIM and mobile data | Previous UIM selection timed out. Check detection, registration and data separately. |
| [ ] | SMS and calls | Untested. Include two-way call audio when testing with consent. |
| [ ] | Headphones and earpiece | WCD937x and ALSA UCM routes added. Test jack switching at low volume. |
| [ ] | Built-in and headset mics | Verify both captures and microphone selection. |
| [x] | Amplifier identification | Sony's recovery kernel detected AW882xx at 0x34 on the test phone. The 0x35 probe failed. |
| [ ] | Loudspeaker | Test AW882xx playback at low volume. FS1958 is unsupported. |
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
sudo apt install git python3 openssl sudo kpartx e2fsprogs android-sdk-libsparse-utils fastboot device-tree-compiler
git clone https://github.com/ShadowNineX/xperia-pmos.git
cd xperia-pmos
zip="$HOME/Downloads/SW_binaries_for_Xperia_Android_13_4.19_v4a_lena.zip"
build="$HOME/pdx213-release"
bash scripts/build.sh "$zip" "$build"
```

In WSL, set `zip` to `/mnt/c/Users/<Windows-user>/Downloads/SW_binaries_for_Xperia_Android_13_4.19_v4a_lena.zip`. If pmbootstrap needs direct root privileges for WSL mounts, use `sudo bash scripts/build.sh "$zip" "$build"` from the start and keep the same user for retries.

The default **release** profile keeps Nura's regular USB modes and excludes the serial console and development tools. The profile name describes the image contents. This is still an experimental port.

The script fetches pmbootstrap 3.13.1 and v26.12 pmaports, verifies the Sony ZIP and builds the device, firmware, kernel and [modem service](modem/ta-service-pdx213) packages. It creates a raw pmbootstrap pair under `export/`, then packs the Sony layout under **`images/`**. Only use the latter for flashing. Keep `boot.img`, `dtbo.img`, `vbmeta.img` and `sony-pdx213.img` together. The last file is a symlink. To save an independent copy use `cp -L "$build"/images/*.img /path/to/private-directory/`.

The packer signs both boot partition hashes with a one-time, in-memory RSA key and verifies the manifest. The bootloader stays unlocked. The ephemeral key proves local consistency, not publisher identity. For repeat signing use `scripts/pack.py --key` with an external RSA-4096 key path. A retry reuses staged sources. Use a **new** build directory after source edits or when switching profiles.

For a **development** image with a USB login prompt and `pdx213-check`, use a separate directory and one extra flag. Keep the same `build` variable for the flash commands below.

```bash
build="$HOME/pdx213-development"
bash scripts/build.sh "$zip" "$build" --development
```

- Set `PDX213_PREPARE_ONLY=1` to download and stage without compiling.
- Add `--aw882xx` only if the handset's actual speaker chip is confirmed as AW882xx at I²C address 0x34. Sony's board files also list FS1958 at 0x35 sharing the reset line. If you are unsure, use the standard build. Selecting an absent chip can prevent all audio from registering.

## Fastboot checks and experimental installation

**A full flash destroys all user data and replaces boot, dtbo and vbmeta on the active slot.** Back up first. Keep stock recovery media for the exact model and a stable USB connection. The helper leaves the bootloader lock, verification settings, other slot, calibration and radio partitions alone.

Power off, hold Volume Up and connect USB for fastboot. On Windows, follow [Microsoft's USB passthrough instructions](https://learn.microsoft.com/windows/wsl/connect-usb). Run `usbipd list` and identify the Sony fastboot device (`0fce:0dde`). In administrator PowerShell run `usbipd bind --busid <BUSID>` once. Then run `usbipd attach --wsl --busid <BUSID>`. Reattach after a reconnect if needed.

```bash
# From the repository in Linux. First check images, model, unlock, slot and sizes.
sudo python3 scripts/flash.py "$build/images"
```

For a full install on the spare phone, add `--erase-userdata` to the dry run. The helper writes userdata in sparse chunks, then writes the three signed boot files. If any transfer fails, stay in fastboot and inspect the error. After all writes succeed, run `sudo fastboot reboot` with only the target phone attached.

Use `--boot-only` only for an existing installation of **that exact userdata image**. Fastboot cannot read back the installed UUID. New builds usually generate a new UUID and may contain different modules. A boot-only update cannot install new packages. Never flash the raw image from `export/` directly.

If Sony rejects the boot, record the exact message and query `fastboot getvar current-slot` and `fastboot getvar slot-unbootable:a` (or `:b`). Do not keep retrying a rejected image. To return to Android, restore matching stock firmware using Sony's supported recovery tools for your device and reinitialize userdata. Switching slots alone cannot restore Android data. Keep the bootloader unlocked while custom images are installed.

## Direct USB console for development

The development image exposes a USB CDC ACM login prompt once Linux reaches userspace. Keep the cable connected after reboot. The fastboot connection drops and the phone reappears as a different USB device. Use Windows directly for the new COM port. Leave the serial device on Windows if you're building in WSL.

- On Windows, run `pwsh -File scripts/console.ps1`. The script waits for one matching device. Press Ctrl+] to disconnect.
- On Linux, run `tio /dev/ttyACM0` with the correct port, or use another terminal at 115200 baud.
- Press Enter and sign in as `user` with the PIN chosen during the build. Run `pdx213-check` for a read-only report. Use `passwd` to change any public test PIN before joining a network.

The USB console is independent of Wi-Fi, DHCP and the graphical session. It cannot show bootloader logs or very early kernel failures. To switch to Nura's regular USB modes, run `sudo touch /etc/pdx213-use-nura-usb` on the phone and reboot. To switch back, remove that marker in the phone's terminal and reboot.

## Verify and maintain

Run `python3 -m unittest discover -s tests -v` in Linux. The two optional ALSA tests need `alsa-utils` and recent `alsa-ucm-conf` files. They use a virtual card and cannot prove that the phone makes sound.

After a development image boots, check `uname -r`, `systemctl --failed`, `cat /proc/asound/cards`, `alsaucm listcards` and `wpctl status`. Test audio at low volume. Watch for modem restarts for five minutes before checking SIM registration. A running Wi-Fi connection alone doesn't prove the modem is stable.

Kernel updates currently require a matched boot image. Do not mix builds or reflash userdata to perform a routine upgrade. AI agents working on the repo should read [docs/ai/README.md](docs/ai/README.md).

Keep Sony binaries, generated images, local credentials, signing keys and unredacted device logs outside Git.
