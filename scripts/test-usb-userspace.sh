#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=build/usb-test-rootfs
rm -rf -- "$out"
mkdir -p "$out"
cp -a build/usb-rootfs/. "$out/"
# Separate test archive; credentials are generated only within the guest.
rm -f "$out/root/.ssh/authorized_keys"
cat > "$out/init" <<'GUEST'
#!/bin/sh
export PATH=/bin:/sbin:/usr/bin:/usr/sbin HOME=/root
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mkdir -p /dev/pts /var/run
mount -t devpts devpts /dev/pts
ip link set lo up
fail() { echo "OPENSTICK_SSH_FAIL: $*"; poweroff -f; while :; do sleep 1; done; }
dropbearkey -t ed25519 -f /tmp/testkey >/tmp/testpub || fail keygen
grep '^ssh-ed25519 ' /tmp/testpub > /root/.ssh/authorized_keys || fail public-key
chmod 600 /root/.ssh/authorized_keys
dropbearkey -t ed25519 -f /tmp/hostkey >/dev/null || fail hostkey
dropbear -F -E -j -k -r /tmp/hostkey -p 127.0.0.1:2222 -P /var/run/dropbear.pid &
sleep 1
timeout 8 dbclient -y -i /tmp/testkey -p 2222 root@127.0.0.1 'echo OPENSTICK_SSH_COMMAND_OK; uname -m' || fail authorized-login
dropbearkey -t ed25519 -f /tmp/wrongkey >/dev/null || fail wrong-keygen
timeout 8 dbclient -y -i /tmp/wrongkey -p 2222 root@127.0.0.1 'echo UNEXPECTED_LOGIN' >/tmp/wrong.log 2>&1
rc=$?
cat /tmp/wrong.log
[ "$rc" -ne 0 ] && [ "$rc" -ne 124 ] && grep -q 'No auth methods could be used' /tmp/wrong.log || fail wrong-key-test
echo OPENSTICK_SSH_WRONG_KEY_REJECTED
echo OPENSTICK_SSH_SELFTEST_OK
poweroff -f
while :; do sleep 1; done
GUEST
chmod 755 "$out/init"
(cd "$out"; find . -print0 | LC_ALL=C sort -z | cpio --null --owner=0:0 -o -H newc --quiet | gzip -n -9) > build/usb-test-initramfs.cpio.gz
timeout 35 qemu-system-aarch64 -machine virt -cpu cortex-a53 -m 256M -nographic -nic none -no-reboot -kernel build/qemu-kernel/arch/arm64/boot/Image -initrd build/usb-test-initramfs.cpio.gz -append 'console=ttyAMA0 rdinit=/init' </dev/null >build/usb-userspace-test.log 2>&1 || { tail -30 build/usb-userspace-test.log; exit 1; }
grep -q '^OPENSTICK_SSH_COMMAND_OK' build/usb-userspace-test.log
grep -q '^OPENSTICK_SSH_WRONG_KEY_REJECTED' build/usb-userspace-test.log
grep -q '^OPENSTICK_SSH_SELFTEST_OK' build/usb-userspace-test.log
tail -25 build/usb-userspace-test.log
