#!/bin/bash
# Build against the exact selected known kernel.
set -euo pipefail
cd "$(dirname "$0")/.."
p=build/lab-sd-overlay
orig=build/mt6735-diagnostic
hash=b880a34b542597a372eb029cf3e1c3b6247966d183902716c1c75a78633d4baf
case ${1:-} in
 "") ;;
 --pio-kernel) orig=build/mt6735-pio-diagnostic; p=build/lab-sd-overlay-pio; hash=a4046f181d0382cb23947e132ecbc39583cd107fae602d5d303258cd8d40f8de ;;
 *) exit 2 ;;
esac
printf '%s  %s\n' "$hash" "$orig/arch/arm64/boot/Image" | sha256sum -c -
mkdir -p "$p"
cp modules/lab-sd-overlay/{Makefile,lab_sd_overlay.c} "$p/"
dtc -@ -I dts -O dtb -o "$p/sd.dtbo" modules/lab-sd-overlay/sd-overlay.dts
# The original live DT lacks __symbols__; no external fixups are needed.
fdtput -r "$p/sd.dtbo" /__symbols__
fdtget -l "$p/sd.dtbo" /__local_fixups__ >/dev/null
python3 - "$p" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);b=(p/'sd.dtbo').read_bytes();(p/'sd_overlay_blob.h').write_text('static const unsigned char sd_overlay_blob[] __aligned(8) = {\n'+','.join(f'0x{x:02x}' for x in b)+'\n};\n')
PY
if [[ ! -e "$orig/Module.symvers" ]]; then cp "$orig/vmlinux.symvers" "$orig/Module.symvers"; fi
cmp "$orig/Module.symvers" "$orig/vmlinux.symvers"
make -j2 -C sources/linux O="$PWD/$orig" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- modules_prepare
make -j2 -C sources/linux O="$PWD/$orig" M="$PWD/$p" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- modules
sha256sum "$p/lab_sd_overlay.ko"
