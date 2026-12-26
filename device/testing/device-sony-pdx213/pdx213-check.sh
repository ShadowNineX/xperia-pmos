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
	ModemManager qbootctl hexagonrpcd-adsp-sensorspd; do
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
for supply in /sys/class/power_supply/*; do
	[ -r "$supply/status" ] || continue
	printf '%s %s\n' "${supply##*/}" "$(cat "$supply/status")"
done

echo "Audio"
cat /proc/asound/cards /proc/asound/pcm
alsaucm listcards
systemctl --user is-active pipewire wireplumber
