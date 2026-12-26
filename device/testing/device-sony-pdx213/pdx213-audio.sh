#!/bin/sh
# PulseAudio can open MultiMedia1 before the WCD937x route is ready. Reopen
# only a newly selected receiver sink once UCM has enabled its SoundWire ports.
set -u
export LC_ALL=C

reopen_receiver() {
	case "$2" in
		alsa_output.platform-sound.HiFi__Speaker[234]__sink|\
		alsa_output.platform-sound.HiFi__Earpiece__sink|\
		alsa_output.platform-sound.Voice_Call__Earpiece__sink)
			# Use the observed index so a concurrent profile change cannot
			# suspend the next output, a headset or a Bluetooth device.
			pactl suspend-sink "$1" 1 && pactl suspend-sink "$1" 0
			;;
	esac
}

check_sink() {
	pactl list short sinks | while read -r index name rest; do
		if [ "$index" = "$1" ] || [ "$1" = initial ]; then
			reopen_receiver "$index" "$name"
		fi
	done
}

check_sink initial
pactl subscribe | while read -r event action on kind id; do
	if [ "$action" = "'new'" ] && [ "$kind" = sink ]; then
		check_sink "${id#\#}"
	fi
done
