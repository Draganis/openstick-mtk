#!/bin/bash
# Build only; the experimental module requires the exact live allocation and guards.
set -euo pipefail
cd "$(dirname "$0")/.."
orig=build/mt6735-pio-diagnostic
p=build/lab-consys-start
printf '%s  %s\n' a4046f181d0382cb23947e132ecbc39583cd107fae602d5d303258cd8d40f8de "$orig/arch/arm64/boot/Image" | sha256sum -c -
cmp "$orig/Module.symvers" "$orig/vmlinux.symvers"
mkdir -p "$p" build/lab-consys-emi
cp modules/lab-consys-emi/{Makefile,lab_consys_emi.c} build/lab-consys-emi/
make -j2 -C sources/linux O="$PWD/$orig" M="$PWD/build/lab-consys-emi" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- modules
cp modules/lab-consys-start/{Makefile,lab_consys_start.c,wmt_rx.h,emi_layout.h,stp_full.h} "$p/"
make -j2 -C sources/linux O="$PWD/$orig" M="$PWD/$p" KBUILD_EXTRA_SYMBOLS="$PWD/build/lab-consys-emi/Module.symvers" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- modules
sha256sum "$p/lab_consys_start.ko"
