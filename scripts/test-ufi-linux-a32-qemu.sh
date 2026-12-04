#!/bin/bash
# Isolated virtual-board smoke test. No physical-device access or networking.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
k=$root/build/mt6735-a32-diagnostic
p=$root/build/qemu-a32-smoke
umask 077
mkdir -p "$p"
(cd "$k"; sha256sum -c SHA256SUMS)
dtc -I dts -O dtb -o "$p/test.dtb" tools/qemu-a32-smoke.dts
d=$(mktemp -d "$p/root.XXXXXX")
trap 'rm -rf -- "$d"' EXIT
(cd "$d"; gzip -dc "$k/initramfs-a32.cpio.gz" | cpio -id --quiet --no-absolute-filenames)
cat > "$d/test-init" <<'INIT'
#!/bin/sh
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mkdir -p /dev/pts
mount -t devpts devpts /dev/pts
mount -t configfs configfs /sys/kernel/config
echo '<6>A32_SMOKE_INIT_ENTERED' >/dev/kmsg
test "$(uname -m)" = armv7l
test "$(printf abc | sha256sum | cut -d' ' -f1)" = ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
/bin/dropbear -V >/tmp/dropbear-version 2>&1
grep -q 'Dropbear v2025.89' /tmp/dropbear-version
echo '<6>A32_SMOKE_BUSYBOX_DROPBEAR_CONFIGFS_OK' >/dev/kmsg
echo '<6>A32_SMOKE_COMPLETE' >/dev/kmsg
sync
poweroff -f
while :; do sleep 60; done
INIT
chmod +x "$d/test-init"
(cd "$d"; find . -print0 | LC_ALL=C sort -z | cpio --null --owner=0:0 -o -H newc --quiet | gzip -n -9) >"$p/test-initramfs.cpio.gz"
rc=0
# QEMU orangepi-pc requires four virtual CPUs and 1 GiB RAM. The target
# kernel is UP. The virtual machine is not a model of MT6735.
timeout 15 qemu-system-arm -M orangepi-pc -m 1024M -smp 4 -nographic -nic none -no-reboot \
 -kernel "$k/arch/arm/boot/zImage" -dtb "$p/test.dtb" -initrd "$p/test-initramfs.cpio.gz" \
 -append 'earlycon=uart8250,mmio32,0x01c28000 keep_bootcon rdinit=/test-init loglevel=8 maxcpus=1' >"$p/boot.log" 2>&1 || rc=$?
# Without a virtual poweroff driver, Linux halts and timeout stops QEMU.
test "$rc" = 0 || test "$rc" = 124
for marker in A32_SMOKE_INIT_ENTERED A32_SMOKE_BUSYBOX_DROPBEAR_CONFIGFS_OK A32_SMOKE_COMPLETE; do
 tr -d '\r' <"$p/boot.log" | grep -Fx "$marker"
done
! grep -q 'Kernel panic' "$p/boot.log"
echo QEMU_A32_SMOKE_OK
