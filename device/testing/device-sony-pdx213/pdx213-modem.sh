#!/bin/sh
# The XQ-BT52 modem can start with DMS stuck in "shutting-down" even
# though both WWAN switches are on. Leave intentional radio modes alone.
set -eu
export LC_ALL=C

wwan_enabled() {
	[ "$(nmcli -t -f WWAN,WWAN-HW radio)" = enabled:enabled ]
}

mode() {
	timeout 4 qmicli -p -d qrtr://0 --dms-get-operating-mode |
		sed -n "s/^[[:space:]]*Mode: '\([^']*\)'.*/\1/p"
}

# Let ModemManager finish probing. Only recover a persistent shutdown state,
# once per boot, with the current network policy checked immediately before it.
sleep 5
wwan_enabled || exit 0
[ "$(mode)" = shutting-down ] || exit 0
sleep 5
[ "$(mode)" = shutting-down ] || exit 0
wwan_enabled || exit 0
echo "pdx213: WWAN enabled but modem still shutting down, requesting online mode"
timeout 8 qmicli -p -d qrtr://0 --dms-set-operating-mode=online
[ "$(mode)" = online ]
