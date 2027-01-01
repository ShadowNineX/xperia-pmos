#!/bin/sh
# The sensor DSP spends about a minute on Sony's settings after boot. The proxy
# looks for sensors once, so restart it when the first real reading arrives.
set -eu
tries=${1:-60}
while [ "$tries" -gt 0 ]; do
	if timeout 6 ssccli --sensor accelerometer --timeout 2 2>/dev/null |
		grep -q measurement; then
		exec systemctl --no-block restart iio-sensor-proxy.service
	fi
	tries=$((tries - 1))
	sleep 2
done
echo "pdx213: no accelerometer reading from the sensor DSP" >&2
exit 1
