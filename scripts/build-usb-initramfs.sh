#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${1:?Usage: build-usb-initramfs.sh public-key-file}"
key=$(realpath "$1")
awk 'NF { if (++n != 1 || $1 != "ssh-ed25519" || $2 !~ /^[A-Za-z0-9+\/=]+$/) exit 1 } END { if (n != 1) exit 1 }' "$key"
ssh-keygen -l -f "$key" >/dev/null
base=build/rootfs
bin=build/dropbear/dropbear-2025.89/dropbearmulti
out=build/usb-rootfs
rm -rf -- "$out"
mkdir -p "$out"
cp -a "$base/." "$out/"
install -m 755 rootfs-usb/init "$out/init"
install -m 755 rootfs-usb/usb-gadget "$out/sbin/usb-gadget"
install -m 755 "$bin" "$out/bin/dropbearmulti"
aarch64-linux-gnu-strip "$out/bin/dropbearmulti"
for name in dropbear dropbearkey dbclient; do ln -sf dropbearmulti "$out/bin/$name"; done
mkdir -p "$out/root/.ssh" "$out/etc/dropbear" "$out/var/run" "$out/dev/pts"
chmod 700 "$out/root" "$out/root/.ssh"
install -m 600 "$key" "$out/root/.ssh/authorized_keys"
printf 'root:!:0:0:root:/root:/bin/sh\n' > "$out/etc/passwd"
printf 'root:x:0:\n' > "$out/etc/group"
printf '/bin/sh\n' > "$out/etc/shells"
printf 'passwd: files\ngroup: files\nshadow: files\nhosts: files dns\n' > "$out/etc/nsswitch.conf"
(cd "$out"; find . -print0 | LC_ALL=C sort -z | cpio --null --owner=0:0 -o -H newc --quiet | gzip -n -9) > build/usb-initramfs.cpio.gz
gzip -t build/usb-initramfs.cpio.gz
