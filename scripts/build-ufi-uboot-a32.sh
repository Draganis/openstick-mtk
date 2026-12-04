#!/bin/bash
# Offline compilation only. Never accesses the physical stick.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
rev=3d74bf168618b78567c31b3f4ec96430f3b565c8
src=$root/sources/u-boot-mt6735
work=$root/sources/u-boot-ufi-a32
out=$root/build/u-boot-ufi-a32
patch=$root/patches/uboot-ufi-a32-combined.patch
cross=arm-none-eabi-
test "$(git -C "$src" rev-parse HEAD)" = "$rev"
test -z "$(git -C "$src" status --porcelain)"
if [ ! -d "$work" ]; then
 git -C "$src" worktree add --detach "$work" "$rev"
fi
test "$(git -C "$work" rev-parse HEAD)" = "$rev"
if git -C "$work" diff --quiet HEAD; then
 git -C "$work" apply --check "$patch"
 git -C "$work" apply "$patch"
fi
git -C "$work" diff --no-color HEAD | cmp - "$patch"
git -C "$work" diff --check HEAD
test -z "$(git -C "$work" ls-files --others --exclude-standard | grep -v '^arch/arm/dts/ufi6735w-a32.dts$' || true)"
mkdir -p "$out"
cp "$root/boards/ufi6735w-a32.dts" "$work/arch/arm/dts/ufi6735w-a32.dts"
cp "$root/boards/ufi6735w-acm.env" "$out/default.env"
cp "$root/configs/ufi6735w-a32-uboot_defconfig" "$out/.config"
cd "$work"
scripts/config --file "$out/.config" --set-str DEFAULT_ENV_FILE "$out/default.env"
make O="$out" CROSS_COMPILE="$cross" olddefconfig >"$out/config.log" 2>&1
for c in CPU_V7A SYS_ARM_CACHE_CP15 SYS_ICACHE_OFF SYS_DCACHE_OFF USB_FUNCTION_ACM USB_MUSB_PIO_ONLY CMD_BOOTZ ENV_IS_NOWHERE HUSH_PARSER HASH_VERIFY; do
 grep -qx "CONFIG_${c}=y" "$out/.config"
done
for c in ARM64 SYS_ARCH_TIMER SYS_ARM_MMU ARMV7_NONSEC ARMV7_PSCI CMD_BOOTI USE_BOOTCOMMAND MMC_WRITE FAT_WRITE EXT4_WRITE CMD_SAVEENV CMD_ERASEENV USB_FUNCTION_MASS_STORAGE USB_FUNCTION_SDP USB_FUNCTION_FASTBOOT; do
 ! grep -qx "CONFIG_${c}=y" "$out/.config"
done
grep -qx 'CONFIG_BOOTDELAY=-1' "$out/.config"
make O="$out" CROSS_COMPILE="$cross" -j4 u-boot.bin >"$out/build.log" 2>&1 || { tail -40 "$out/build.log"; exit 1; }
d="$out/dts/dt.dtb"
test "$(fdtget -t x "$d" /memory reg)" = '48000000 8000000'
test "$(fdtget -t s "$d" /soc/mmc@11230000 status)" = disabled
test "$(fdtget -t s "$d" /soc/usb@11200000 dr_mode)" = peripheral
test "$(fdtget -t u "$d" /soc/mmc@11240000 max-frequency)" = 400000
python3 - "$out" <<'PY'
from pathlib import Path
import struct,sys
p=Path(sys.argv[1])
b=(p/'u-boot.bin').read_bytes()
d=(p/'dts/dt.dtb').read_bytes()
e=(p/'u-boot').read_bytes()
assert b==(p/'u-boot-nodtb.bin').read_bytes()+d
assert e[:6]==b'\x7fELF\x01\x01'
assert struct.unpack_from('<H',e,18)[0]==40
assert len(b)+512<=524288
print("AARCH32_OFFLINE_BUILD_OK",len(b),"partition_capacity_margin",524288-len(b)-512)
PY
cd "$out"
sha256sum u-boot.bin dts/dt.dtb .config >SHA256SUMS
sha256sum -c SHA256SUMS
