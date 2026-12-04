#!/bin/bash
# Compile and validate the existing diagnostic modules only. Never load modules.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
src=$root/sources/linux
k=$root/build/mt6735-a32-diagnostic
out=$root/build/modules-a32
cross=arm-linux-gnueabihf-
test "$(git -C "$src" rev-parse HEAD)" = a62a3e8f93c1f1d047167c6944339732ffa38f54
test -z "$(git -C "$src" status --porcelain)"
(cd "$k"; sha256sum -c SHA256SUMS.kernel)
mkdir -p "$out"
if [ ! -e "$k/Module.symvers" ]; then cp "$k/vmlinux.symvers" "$k/Module.symvers"; fi
cmp "$k/vmlinux.symvers" "$k/Module.symvers"
make -C "$src" O="$k" ARCH=arm CROSS_COMPILE="$cross" -j4 modules_prepare >"$out/prepare.log" 2>&1
release=$(cat "$k/include/config/kernel.release")
modules=(lab-sd-overlay lab-emmc-overlay lab-pmic-wrapper lab-vcn18 lab-vcn33-wifi lab-consys-emi lab-consys-emi-trace lab-consys-start lab-btif lab-consys-clock lab-wmt-query)
files=()
for m in "${modules[@]}"; do
 p=$out/$m
 mkdir -p "$p"
 cp modules/"$m"/Makefile modules/"$m"/*.c "$p/"
 case "$m" in
 lab-sd-overlay|lab-emmc-overlay|lab-pmic-wrapper)
  case "$m" in lab-sd-overlay) n=sd;; lab-emmc-overlay) n=emmc;; *) n=pmic;; esac
  dtc -@ -I dts -O dtb -o "$p/$n.dtbo" modules/"$m"/"$n-overlay.dts" >"$p/dtc.log" 2>&1
  if [ "$n" != pmic ]; then fdtput -r "$p/$n.dtbo" /__symbols__; fi
  python3 - "$p" "$n" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);n=sys.argv[2];b=(p/(n+'.dtbo')).read_bytes()
(p/(n+'_overlay_blob.h')).write_text('static const unsigned char '+n+'_overlay_blob[] __aligned(8) = {\n'+','.join(f'0x{x:02x}' for x in b)+'\n};\n')
PY
  ;;
 lab-consys-start) cp modules/"$m"/*.h "$p/";;
 esac
 extra=()
 case "$m" in lab-consys-emi-trace|lab-consys-start) extra=("KBUILD_EXTRA_SYMBOLS=$out/lab-consys-emi/Module.symvers");; esac
 make -C "$src" O="$k" M="$p" ARCH=arm CROSS_COMPILE="$cross" -j4 "${extra[@]}" modules >"$p/build.log" 2>&1 || { tail -30 "$p/build.log"; exit 1; }
 f=$p/${m//-/_}.ko
 test -f "$f"
 LC_ALL=C "${cross}readelf" -h "$f" | grep -Eq 'Class:[[:space:]]+ELF32'
 LC_ALL=C "${cross}readelf" -h "$f" | grep -Eq 'Machine:[[:space:]]+ARM$'
 test "$(modinfo -F vermagic "$f" | awk '{print $1}')" = "$release"
 files+=("$m/${m//-/_}.ko")
 echo "MODULE_OK $m $release"
done
cd "$out"
sha256sum "${files[@]}" >SHA256SUMS
sha256sum -c SHA256SUMS
echo ARM32_MODULES_OFFLINE_OK
