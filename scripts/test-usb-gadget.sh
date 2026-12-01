#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=build/usb-gadget-test-rootfs
rm -rf -- "$out"
mkdir -p "$out"
cp -a build/usb-rootfs/. "$out/"
rm -f "$out/root/.ssh/authorized_keys"
cat > "$out/init" <<'GUEST'
#!/bin/sh
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
fail() { echo "OPENSTICK_USB_FAIL: $*"; poweroff -f; while :; do sleep 1; done; }
/sbin/usb-gadget || fail gadget-setup
G=/sys/kernel/config/usb_gadget/openstick
iface=$(cat "$G/functions/ecm.usb0/ifname")
ip addr show dev "$iface" | grep -q '10.77.0.2/30' || fail ip-configuration
for attempt in $(seq 1 15); do
    [ -c /dev/ttyGS0 ] && [ -c /dev/ttyACM0 ] && break
    sleep 1
done
[ -c /dev/ttyGS0 ] && [ -c /dev/ttyACM0 ] || fail serial-enumeration
hostif=
for net in /sys/class/net/*; do
    [ "${net##*/}" != "$iface" ] || continue
    [ "$(cat "$net/address")" = '02:77:00:00:00:01' ] && hostif=${net##*/}
done
[ -n "$hostif" ] || fail ecm-host-enumeration
ip link set "$hostif" up || fail host-link
ip addr show
ls -l /dev/ttyGS0 /dev/ttyACM0
echo OPENSTICK_USB_ENUMERATION_OK
poweroff -f
while :; do sleep 1; done
GUEST
chmod 755 "$out/init"
(cd "$out"; find . -print0 | LC_ALL=C sort -z | cpio --null --owner=0:0 -o -H newc --quiet | gzip -n -9) > build/usb-gadget-test-initramfs.cpio.gz
timeout 60 qemu-system-aarch64 -machine virt -cpu cortex-a53 -m 256M -nographic -nic none -no-reboot -kernel build/qemu-usb-kernel/arch/arm64/boot/Image -initrd build/usb-gadget-test-initramfs.cpio.gz -append 'console=ttyAMA0 rdinit=/init' </dev/null >build/usb-gadget-test.log 2>&1 || { tail -35 build/usb-gadget-test.log; exit 1; }
grep -q '^OPENSTICK_USB_ENUMERATION_OK' build/usb-gadget-test.log
tail -30 build/usb-gadget-test.log
