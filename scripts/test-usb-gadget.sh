#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
kernel=build/qemu-usb-kernel/arch/arm64/boot/Image
extra=
case "${1:-}" in
    '') ;;
    --network) kernel=build/qemu-usb-netns-kernel/arch/arm64/boot/Image; extra=openstick.nettest=1 ;;
    *) echo "Usage: $0 [--network]" >&2; exit 2 ;;
esac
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
# Test both directions over the virtual ACM data endpoints.
exec 3<>/dev/ttyACM0 || fail open-host-serial
exec 4<>/dev/ttyGS0 || fail open-gadget-serial
stty raw -echo <&3 || fail host-serial-mode
stty raw -echo <&4 || fail gadget-serial-mode
printf '%s' 'OPENSTICK_HOST' >&3
received=$(timeout 5 dd bs=1 count=14 <&4 2>/dev/null) || fail host-to-gadget-read
[ "$received" = OPENSTICK_HOST ] || fail host-to-gadget-content
printf '%s' 'OPENSTICK_DEVICE' >&4
received=$(timeout 5 dd bs=1 count=16 <&3 2>/dev/null) || fail gadget-to-host-read
[ "$received" = OPENSTICK_DEVICE ] || fail gadget-to-host-content
exec 3>&- 4>&-
echo OPENSTICK_USB_SERIAL_BIDIRECTIONAL_OK
if grep -qw openstick.nettest=1 /proc/cmdline; then
    # Move the virtual host endpoint out of the gadget's network namespace.
    # This prevents Linux from delivering the request as local traffic.
    unshare -n sh -c 'touch /tmp/hostns-ready; exec sleep 60' &
    nspid=$!
    for i in $(seq 1 5); do
        [ -f /tmp/hostns-ready ] && break
        sleep 1
    done
    [ -f /tmp/hostns-ready ] || fail create-host-netns
    [ "$(readlink /proc/self/ns/net)" != "$(readlink /proc/$nspid/ns/net)" ] || fail same-netns
    ip link set "$hostif" down || fail host-link-down
    ip link set "$hostif" netns "$nspid" || fail move-host-link
    nsenter -t "$nspid" -n ip link set lo up || fail host-loopback
    nsenter -t "$nspid" -n ip addr add 10.77.0.1/30 dev "$hostif" || fail host-address
    nsenter -t "$nspid" -n ip link set "$hostif" up || fail host-link-up
    tx_before=$(cat "/sys/class/net/$iface/statistics/tx_packets")
    rx_before=$(cat "/sys/class/net/$iface/statistics/rx_packets")
    timeout 8 nsenter -t "$nspid" -n ping -c 1 -W 2 10.77.0.2 || fail host-ping
    timeout 8 ping -c 1 -W 2 10.77.0.1 || fail gadget-ping
    mkdir -p /dev/pts /var/run
    mount -t devpts devpts /dev/pts || fail devpts
    dropbearkey -t ed25519 -f /tmp/testkey >/tmp/testpub || fail client-key
    grep '^ssh-ed25519 ' /tmp/testpub > /root/.ssh/authorized_keys || fail authorized-key
    chmod 600 /root/.ssh/authorized_keys
    dropbearkey -t ed25519 -f /tmp/hostkey >/dev/null || fail host-key
    dropbear -F -E -j -k -r /tmp/hostkey -p 10.77.0.2:22 -P /var/run/dropbear.pid &
    sleep 1
    nsenter -t "$nspid" -n timeout 8 dbclient -y -i /tmp/testkey root@10.77.0.2 'echo OPENSTICK_USB_SSH_COMMAND_OK; uname -m' || fail usb-ssh
    tx_after=$(cat "/sys/class/net/$iface/statistics/tx_packets")
    rx_after=$(cat "/sys/class/net/$iface/statistics/rx_packets")
    [ "$tx_after" -gt "$tx_before" ] && [ "$rx_after" -gt "$rx_before" ] || fail packet-counters
    echo "USB gadget packets: tx $tx_before -> $tx_after, rx $rx_before -> $rx_after"
    echo OPENSTICK_USB_ETHERNET_OK
    kill "$nspid"
fi
poweroff -f
while :; do sleep 1; done
GUEST
chmod 755 "$out/init"
(cd "$out"; find . -print0 | LC_ALL=C sort -z | cpio --null --owner=0:0 -o -H newc --quiet | gzip -n -9) > build/usb-gadget-test-initramfs.cpio.gz
timeout 60 qemu-system-aarch64 -machine virt -cpu cortex-a53 -m 256M -nographic -nic none -no-reboot -kernel "$kernel" -initrd build/usb-gadget-test-initramfs.cpio.gz -append "console=ttyAMA0 rdinit=/init $extra" </dev/null >build/usb-gadget-test.log 2>&1 || { tail -35 build/usb-gadget-test.log; exit 1; }
grep -q '^OPENSTICK_USB_ENUMERATION_OK' build/usb-gadget-test.log
grep -q '^OPENSTICK_USB_SERIAL_BIDIRECTIONAL_OK' build/usb-gadget-test.log
if [ -n "$extra" ]; then
    grep -q '^OPENSTICK_USB_SSH_COMMAND_OK' build/usb-gadget-test.log
    grep -q '^OPENSTICK_USB_ETHERNET_OK' build/usb-gadget-test.log
fi
tail -30 build/usb-gadget-test.log
