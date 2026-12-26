#!/bin/sh
# Run from a terminal on the phone or its USB serial console.
# Avoid subscriber IDs, network names, serial numbers and raw kernel logs.

echo "System"
uname -r
grep '^PRETTY_NAME=' /etc/os-release
findmnt -no SOURCE,FSTYPE /
df -h / | tail -1
printf 'Uptime in seconds: '
cut -d. -f1 /proc/uptime
for unit in msm-firmware-loader ta-service-pdx213 rmtfs tqftpserv msm-modem-uim-selection \
	ModemManager qbootctl hexagonrpcd-adsp-sensorspd iio-sensor-proxy upower; do
	printf '%s ' "$unit"
	systemctl is-active "$unit"
done

echo "Remote processors"
for path in /sys/class/remoteproc/remoteproc*; do
	[ -r "$path/name" ] || continue
	printf '%s %s\n' "$(cat "$path/name")" "$(cat "$path/state")"
done

echo "Firmware"
board=/run/msm-firmware-loader/target/qcom/sm6350/sony/pdx213
for file in adsp.mbn cdsp.mbn modem.mbn wlanmdsp.mbn modem_pr/mcfg/configs; do
	if [ -e "$board/$file" ]; then
		echo "$file present"
	else
		echo "$file missing or inaccessible"
	fi
done

echo "Interfaces"
ls /sys/class/net
ls /sys/class/bluetooth 2>/dev/null
ls /sys/class/nfc 2>/dev/null
grep -h -E 'pm8xxx_vib_ffmemless|s6sy761' /sys/class/input/input*/name
systemctl --user is-active feedbackd
for supply in /sys/class/power_supply/*; do
	[ -r "$supply/status" ] || continue
	printf '%s %s\n' "${supply##*/}" "$(cat "$supply/status")"
done

echo "Sensors and battery"
busctl --system --no-pager introspect net.hadess.SensorProxy /net/hadess/SensorProxy \
	| grep -E 'HasAccelerometer|HasAmbientLight|HasProximity'
grep -E '^POWER_SUPPLY_(STATUS|CAPACITY|VOLTAGE_NOW|CURRENT_NOW)=' \
	/sys/class/power_supply/qcom_qg/uevent

echo "Camera interfaces"
found=no
for node in /sys/class/video4linux/*; do
	[ -r "$node/name" ] || continue
	printf '%s %s\n' "${node##*/}" "$(cat "$node/name")"
	found=yes
done
[ "$found" = yes ] || echo "No V4L2 devices registered"

echo "Audio"
cat /proc/asound/cards /proc/asound/pcm
alsaucm listcards
if command -v pactl >/dev/null; then
	pactl info | grep '^Server Name:'
	pactl list short cards | grep 'platform-sound'
	pactl list short sinks | grep -E 'platform-sound|auto_null'
fi
