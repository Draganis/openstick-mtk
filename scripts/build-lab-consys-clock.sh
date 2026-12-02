#!/bin/bash
# Build experimental clock/ID probe for the exact known clean PIO kernel.
set -euo pipefail
cd "$(dirname "$0")/.."
orig=build/mt6735-pio-diagnostic
p=build/lab-consys-clock
printf '%s  %s\n' a4046f181d0382cb23947e132ecbc39583cd107fae602d5d303258cd8d40f8de "$orig/arch/arm64/boot/Image" | sha256sum -c -
cmp "$orig/Module.symvers" "$orig/vmlinux.symvers"
mkdir -p "$p"
cp modules/lab-consys-clock/{Makefile,lab_consys_clock.c} "$p/"
make -j2 -C sources/linux O="$PWD/$orig" M="$PWD/$p" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- modules
sha256sum "$p/lab_consys_clock.ko"
