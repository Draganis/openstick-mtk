#!/bin/bash
# Build experimental prepowered eMMC overlay against the exact clean PIO kernel.
set -euo pipefail
cd "$(dirname "$0")/.."
orig=build/mt6735-pio-diagnostic
p=build/lab-emmc-overlay
printf '%s  %s\n' a4046f181d0382cb23947e132ecbc39583cd107fae602d5d303258cd8d40f8de "$orig/arch/arm64/boot/Image" | sha256sum -c -
cmp "$orig/Module.symvers" "$orig/vmlinux.symvers"
mkdir -p "$p"
cp modules/lab-emmc-overlay/{Makefile,lab_emmc_overlay.c} "$p/"
dtc -@ -I dts -O dtb -o "$p/emmc.dtbo" modules/lab-emmc-overlay/emmc-overlay.dts
fdtput -r "$p/emmc.dtbo" /__symbols__
python3 - "$p" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);b=(p/'emmc.dtbo').read_bytes();(p/'emmc_overlay_blob.h').write_text('static const unsigned char emmc_overlay_blob[] __aligned(8) = {\n'+','.join(f'0x{x:02x}' for x in b)+'\n};\n')
PY
make -j2 -C sources/linux O="$PWD/$orig" M="$PWD/$p" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- modules
sha256sum "$p/lab_emmc_overlay.ko"
