#!/bin/bash
# Build experimental modules against exact clean PIO kernel; does not load them.
set -euo pipefail
cd "$(dirname "$0")/.."
orig=build/mt6735-pio-diagnostic
printf '%s  %s\n' a4046f181d0382cb23947e132ecbc39583cd107fae602d5d303258cd8d40f8de "$orig/arch/arm64/boot/Image" | sha256sum -c -
cmp "$orig/Module.symvers" "$orig/vmlinux.symvers"
for m in lab-consys-emi lab-wmt-query; do
 p=build/$m; mkdir -p "$p"
 cp modules/"$m"/{Makefile,*.c} "$p/"
 make -j2 -C sources/linux O="$PWD/$orig" M="$PWD/$p" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- modules
 sha256sum "$p"/*.ko
done
