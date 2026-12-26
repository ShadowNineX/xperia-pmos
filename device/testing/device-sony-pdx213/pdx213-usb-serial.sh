#!/bin/sh
# Configure only the Xperia USB device controller. No host networking needed.
set -eu

modprobe libcomposite
modprobe usb_f_acm
set -- /sys/class/udc/*
if [ "$#" -ne 1 ] || [ ! -e "$1" ]; then
	echo "Expected one USB device controller" >&2
	exit 1
fi
controller=${1##*/}
base=/sys/kernel/config/usb_gadget

# Nura's initramfs can leave its temporary USB network gadget attached.
if [ -f "$base/g1/UDC" ] && [ "$(cat "$base/g1/UDC")" = "$controller" ]; then
	echo "" > "$base/g1/UDC"
fi

mkdir -p "$base/pdx213"
cd "$base/pdx213"
if [ "$(cat UDC)" = "$controller" ]; then
	exit 0
fi

# Linux Foundation multifunction gadget with an interface association
# descriptor. Windows should bind usbser to the ACM function, not the
# incompatible ELMO device driver registered for 0525:a4a7 on some hosts.
echo 0x1d6b > idVendor
echo 0x0104 > idProduct
echo 0xef > bDeviceClass
echo 0x02 > bDeviceSubClass
echo 0x01 > bDeviceProtocol
mkdir -p strings/0x409 configs/c.1/strings/0x409 functions/acm.usb0
echo "Nura" > strings/0x409/manufacturer
echo "Xperia 10 III console" > strings/0x409/product
echo "USB serial" > configs/c.1/strings/0x409/configuration
echo 250 > configs/c.1/MaxPower
if [ ! -L configs/c.1/acm.usb0 ]; then
	ln -s functions/acm.usb0 configs/c.1/
fi
echo "$controller" > UDC
