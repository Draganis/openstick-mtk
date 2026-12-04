#!/bin/bash
# Build ARM32 diagnostic userspace locally; no physical device access.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
key=$(realpath "${1:?Usage: build-ufi-initramfs-a32.sh public-key-file}")
awk 'NF { if (++n != 1 || $1 != "ssh-ed25519" || $2 !~ /^[A-Za-z0-9+\/=]+$/) exit 1 } END { if (n != 1) exit 1 }' "$key"
ssh-keygen -l -f "$key" >/dev/null
u=$root/build/userspace-a32
p=$root/build/mt6735-a32-diagnostic
bb=$u/busybox-1.37.0
db=$u/dropbear-2025.89
cross=arm-linux-gnueabihf-
mkdir -p "$u" "$p"
printf '%s  %s\n' 3311dff32e746499f4df0d5df04d7eb396382d7e108bb9250e7b519b837043a4 build/busybox-1.37.0.tar.bz2 0d1f7ca711cfc336dc8a85e672cab9cfd8223a02fe2da0a4a7aeb58c9e113634 build/dropbear/dropbear-2025.89.tar.bz2 | sha256sum -c -
if [ ! -d "$bb" ]; then tar -xjf build/busybox-1.37.0.tar.bz2 -C "$u"; fi
if [ ! -d "$db" ]; then tar -xjf build/dropbear/dropbear-2025.89.tar.bz2 -C "$u"; fi
cp configs/busybox-a32.config "$bb/.config"
make -C "$bb" CROSS_COMPILE="$cross" oldconfig </dev/null >"$u/busybox-config.log" 2>&1
make -C "$bb" CROSS_COMPILE="$cross" -j"${JOBS:-6}" >"$u/busybox-build.log" 2>&1
(
 cd "$db"
 printf '#define DROPBEAR_SVR_PASSWORD_AUTH 0\n#define DROPBEAR_SVR_PAM_AUTH 0\n' >localoptions.h
 ./configure --host=arm-linux-gnueabihf --enable-static --disable-zlib --enable-bundled-libtom --disable-lastlog --disable-utmp --disable-utmpx --disable-wtmp --disable-wtmpx >"$u/dropbear-configure.log" 2>&1
 make -j"${JOBS:-6}" PROGRAMS='dropbear dbclient dropbearkey' MULTI=1 >"$u/dropbear-build.log" 2>&1
)
out=$(mktemp -d "$u/rootfs.XXXXXX")
trap 'rm -rf -- "$out"' EXIT
make -C "$bb" CROSS_COMPILE="$cross" CONFIG_PREFIX="$out" install >"$u/install.log" 2>&1
install -m 755 rootfs-usb/init "$out/init"
install -m 755 rootfs-usb/usb-gadget "$out/sbin/usb-gadget"
install -m 755 "$db/dropbearmulti" "$out/bin/dropbearmulti"
"${cross}strip" "$out/bin/dropbearmulti"
for n in dropbear dropbearkey dbclient; do ln -sf dropbearmulti "$out/bin/$n"; done
mkdir -p "$out"/{proc,sys,dev/pts,etc/dropbear,var/run,run,tmp,mnt,root/.ssh}
chmod 1777 "$out/tmp"
chmod 700 "$out/root" "$out/root/.ssh"
install -m 600 "$key" "$out/root/.ssh/authorized_keys"
printf 'root:!:0:0:root:/root:/bin/sh\n' >"$out/etc/passwd"
printf 'root:x:0:\n' >"$out/etc/group"
printf '/bin/sh\n' >"$out/etc/shells"
printf 'passwd: files\ngroup: files\nshadow: files\nhosts: files dns\n' >"$out/etc/nsswitch.conf"
for f in "$out/bin/busybox" "$out/bin/dropbearmulti"; do
 LC_ALL=C "${cross}readelf" -h "$f" | grep -Eq 'Class:[[:space:]]+ELF32'
 LC_ALL=C "${cross}readelf" -h "$f" | grep -Eq 'Machine:[[:space:]]+ARM$'
 ! "${cross}readelf" -l "$f" | grep -q INTERP
done
test "$(qemu-arm -cpu cortex-a15 "$out/bin/busybox" sh -c 'printf abc | sha256sum' | cut -d' ' -f1)" = ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
qemu-arm "$out/bin/dropbearmulti" dropbear -V
umask 077
(cd "$out"; find . -print0 | LC_ALL=C sort -z | cpio --null --owner=0:0 -o -H newc --quiet | gzip -n -9) >"$p/initramfs-a32.cpio.gz"
gzip -t "$p/initramfs-a32.cpio.gz"
sha256sum "$p/initramfs-a32.cpio.gz"
echo ARM32_USERSPACE_OFFLINE_OK
