# Instructions for AI agents working on this port

Read the user's current request, applicable `AGENTS.md` files and the [hardware checklist](../../README.md#hardware-checklist) first. Check `git status --short --branch` and inspect the relevant diff. Preserve changes you didn't make. Do not rely on a previous agent's WSL directory, cached APKs or phone state.

## Establish the scope

- Target Sony Xperia 10 III XQ-BT52, `sony-pdx213`, SM6350. Do not generalize to Xperia 10 II, Lite, 1 III or another regional variant without checking the hardware.
- For a source or documentation task, keep the phone untouched. A build does not authorize a flash. Require explicit permission covering userdata loss and boot writes before any destructive device command. Never assume authorization from this document.
- Do not publish, push, change bootloader lock state, alter verification settings, write calibration or radio partitions, or use a SIM to contact anyone based on a build request.
- Keep Sony payloads, private signing keys, account credentials and raw phone logs outside version control. Redact identifiers from diagnostic summaries. Use the installer prompt for the local PIN. Never put it in a command, transcript, test fixture or commit.

## Locate the source before editing

| Area | Start here | Check the result |
| --- | --- | --- |
| Fetch, stage and build | `scripts/build.sh`, `scripts/prepare.py` | Prepare a fresh Linux directory using the README. Check both upstream Git revisions and the channel. |
| Boot | `device/testing/device-sony-pdx213/{deviceinfo,kernel-cmdline.conf,modules-initfs}` | Inspect the actual exported header, appended board and root UUID. Use `scripts/check_images.py`. |
| Linux | `device/testing/linux-sony-pdx213/APKBUILD`, patches and config | Apply against a clean upstream tree. Build the kernel, modules and both DTBs. Check the packaged module release matches the kernel. |
| Audio | `pdx213-audio.dtsi`, `pdx213-aw882xx.dtsi`, `0002-wcd937x-channel-map.patch`, `pdx213.conf` and `HiFi.conf` | Check ALSA card registration first, then mixer names, UCM resolution and real playback or capture. |
| Modem and sensors | `20-pdx213.conf`, `pdx213-firmware.sh`, `firmware-sony-pdx213/APKBUILD` | Inspect the actual active slot, mounted files, remote processors and QMI responses. |
| USB writes | `scripts/flash.py` | Keep the default dry run. Verify model, unlock, slot, sizes and the image pair in the same session. |

Keep `device/testing` aligned with the [Nura packaging rules](https://docs.nura.eco/pmaports/main/packaging/device-categorization.html). Preserve package names and command-line keys used by upstream tools. Do not replace every occurrence of `postmarketos` with `nura`. Keep the port independent of stale worktrees and hand-edited images.

## Make and verify a change

1. Edit tracked sources. If an APK input changed, refresh its SHA-512 entry in **source order**. Do not compute a new hash just to silence an unexplained download failure. For a firmware update verify the new Sony source, update the exact filename, ZIP digest and extracted file list, then regenerate the normalized archive and review the manifest. Bump affected package revisions when replacing a built package.
2. Run `bash -n scripts/build.sh`, `sh -n device/testing/device-sony-pdx213/pdx213-firmware.sh` and `python3 -m unittest discover -s tests -v`. These tests run without proprietary files or USB.
3. Build from the repository following the README. A reused directory contains a snapshot of old sources. Use a new directory after edits. Record the two Git revisions, package versions, selected DTB and any compiler warnings that may matter. Never commit generated APKs or an entire pmaports checkout.
4. For kernel changes, use the same pmbootstrap context as the build. With `build` set to the absolute build directory, run the following as its owner. Add `--as-root` before `-c` only if that build was created as root.

```bash
"$build/pmb/pmbootstrap.py" -c "$build/pmbootstrap.cfg" \
    -p "$build/ports" -w "$build/pmbootstrap" kconfig check --categories community linux-sony-pdx213
python3 scripts/check_images.py "$build/export/boot.img" "$build/export/sony-pdx213.img"
```

5. A passing image check proves some structural properties only. It cannot prove the phone will boot. Stop if the target or images disagree. For an authorized installation follow the README. Keep a recoverable image pair and do not rewrite the other slot as a fallback.
6. Run `git diff --check` and inspect the exact files before staging. Check the staged diff for binaries, credentials, unrelated edits and missing sources. Report what actually ran and any unverified items. Follow the user's Git instructions.

## Diagnose the first failing layer

Use read-only diagnostics on an authorized phone. Avoid printing subscriber or device identifiers. If USB never appears, ask for the screen state before inferring a kernel fault. A USB address alone may come from the initramfs.

```sh
uname -r
findmnt -no SOURCE,FSTYPE /
systemctl --failed --no-pager
systemctl is-active msm-firmware-loader rmtfs tqftpserv ModemManager
for path in /sys/class/remoteproc/remoteproc*; do
    cat "$path/name" "$path/state"
done
cat /proc/asound/cards /proc/asound/pcm
alsaucm listcards
wpctl status
```

- **No root filesystem**. Compare the raw ext4 UUID to the command line. Check UFS and PHY built-ins. The workflow produces one ext4 filesystem. Do not try to repair a failed check by editing UUIDs in the boot image.
- **Modem watchdog or UIM failure**. Confirm that `/run/msm-firmware-loader/target/qcom/sm6350/sony/pdx213` resolves `adsp.mbn`, `cdsp.mbn`, `modem.mbn`, `wlanmdsp.mbn` and `modem_pr/mcfg/configs`. Check QRTR service discovery before UIM selection. Inspect filtered kernel events for `DOG detects stalled initialization` for at least five minutes. Wi-Fi can work while the modem is restarting. Do not claim stable telephony based on one `running` result.
- **No audio**. Check deferred probes, ADSP, SoundWire, WCD937x and the `sm8250` ALSA driver in order. Compare actual `amixer` controls with UCM. Keep the default board free of an unconfirmed amplifier. Sony describes two parts sharing reset. Require positive hardware evidence for AW882xx at 0x34 before selecting that tree. Never drive both reset paths. Check the earpiece and jack at low volume and respect microphone privacy.
- **No sensors**. Check active vendor mappings and the loader's `hexagonrpc` paths for DSP files and sensor configuration before changing the kernel.

Update the README checklist only from evidence for the current image. Separate compiled, packaged, booted, enumerated and physically tested results. Record regressions and what remains unknown. Keep this directory focused on instructions for future agents.
