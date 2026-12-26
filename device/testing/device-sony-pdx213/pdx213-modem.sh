#!/bin/sh
# The XQ-BT52 modem can start with DMS stuck in "shutting-down" even
# though both WWAN switches are on. Leave intentional radio modes alone.
set -eu
export LC_ALL=C

radio_state() {
	nmcli -t -f WWAN,WWAN-HW radio
}

mode() {
	timeout 4 qmicli -p -d qrtr://0 --dms-get-operating-mode |
		sed -n "s/^[[:space:]]*Mode: '\([^']*\)'.*/\1/p"
}

# With an empty tray, ModemManager can spend a minute probing both slots.
# Only wait for missing hardware. Stop immediately on either disabled switch.
attempt=0
while :; do
	sleep 5
	case "$(radio_state)" in
		enabled:enabled) break ;;
		enabled:missing)
			attempt=$((attempt + 1))
			[ "$attempt" -lt 18 ] || exit 0
			;;
		*) exit 0 ;;
	esac
done

# Only recover a persistent shutdown state once, after rechecking policy.
[ "$(mode)" = shutting-down ] || exit 0
sleep 5
[ "$(mode)" = shutting-down ] || exit 0
[ "$(radio_state)" = enabled:enabled ] || exit 0
echo "pdx213: WWAN enabled but modem still shutting down, requesting online mode"
timeout 8 qmicli -p -d qrtr://0 --dms-set-operating-mode=online
[ "$(mode)" = online ]
