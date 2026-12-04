#!/bin/bash
# Build the read-only trace collector against the snapshot-enabled allocator ABI.
set -euo pipefail
cd "$(dirname "$0")/.."
orig=build/mt6735-pio-diagnostic
sym=build/lab-consys-emi/Module.symvers
p=build/direct-cal/trace
printf '%s  %s\n' a4046f181d0382cb23947e132ecbc39583cd107fae602d5d303258cd8d40f8de "$orig/arch/arm64/boot/Image" | sha256sum -c -
cmp "$orig/Module.symvers" "$orig/vmlinux.symvers"
grep -q '[[:space:]]openstick_consys_emi_snapshot[[:space:]]' "$sym"
mkdir -p "$p"
cp modules/lab-consys-emi-trace/{Makefile,lab_consys_emi_trace.c} "$p/"
make -j2 -C sources/linux O="$PWD/$orig" M="$PWD/$p" KBUILD_EXTRA_SYMBOLS="$PWD/$sym" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- modules
sha256sum "$p/lab_consys_emi_trace.ko"
