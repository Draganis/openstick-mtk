#!/bin/bash
# Native AArch32 ABI test and ELF dependency resolution only; never run WMT main.
set -euo pipefail
cd "$(dirname "$0")/.."
p=build/radio-bringup/armhf
mkdir -p "$p"
arm-none-eabi-as -o "$p/hello.o" payloads/arm32-userspace-probe.S
arm-none-eabi-ld -Ttext=0x10000 -o "$p/hello" "$p/hello.o"
lib=build/armhf-runtime/sysroot/usr/arm-linux-gnueabihf/lib
cp -L "$lib/ld-linux-armhf.so.3" "$lib/libc.so.6" "$p/"
cp build/vendor-reference/firmware/wmt_loader "$p/"
(cd "$p"; sha256sum hello ld-linux-armhf.so.3 libc.so.6 wmt_loader > SHA256SUMS)
s=(ssh -i "$HOME/.ssh/id_openstick_lab" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=yes -o UserKnownHostsFile="${1:-build/linux-first-boot/pio-clean/known_hosts}" root@10.77.0.2)
"${s[@]}" 'set -e; test "$(tr "\000" "\n" </proc/device-tree/compatible | head -1)" = hilan,ufi6735w-v1.1; mkdir -p /tmp/openstick-armhf; cat /proc/sys/vm/mmap_min_addr'
tar -C "$p" -cf - hello ld-linux-armhf.so.3 libc.so.6 wmt_loader SHA256SUMS | "${s[@]}" 'set -e; cd /tmp/openstick-armhf; tar xf -; sha256sum -c SHA256SUMS; chmod 755 hello ld-linux-armhf.so.3 libc.so.6; chmod 644 wmt_loader; ./hello; ./ld-linux-armhf.so.3 --version; ./ld-linux-armhf.so.3 --library-path . --list ./wmt_loader'
