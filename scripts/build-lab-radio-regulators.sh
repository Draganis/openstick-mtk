#!/bin/bash
# Build only against the known clean PIO kernel. Modules are not loaded here.
set -euo pipefail
cd "$(dirname "$0")/.."
orig=build/mt6735-pio-diagnostic
printf '%s  %s\n' a4046f181d0382cb23947e132ecbc39583cd107fae602d5d303258cd8d40f8de "$orig/arch/arm64/boot/Image" | sha256sum -c -
cmp "$orig/Module.symvers" "$orig/vmlinux.symvers"
for m in lab-pmic-wrapper lab-vcn18 lab-vcn33-wifi; do
 p=build/$m
 mkdir -p "$p"
 cp modules/"$m"/{Makefile,*.c} "$p/"
 if [[ $m == lab-pmic-wrapper ]]; then
  dtc -@ -I dts -O dtb -o "$p/pmic.dtbo" modules/"$m"/pmic-overlay.dts
  python3 - "$p" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);b=(p/'pmic.dtbo').read_bytes();(p/'pmic_overlay_blob.h').write_text('static const unsigned char pmic_overlay_blob[] __aligned(8) = {\n'+','.join(f'0x{x:02x}' for x in b)+'\n};\n')
PY
 fi
 make -j2 -C sources/linux O="$PWD/$orig" M="$PWD/$p" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- modules
 sha256sum "$p"/*.ko
done
