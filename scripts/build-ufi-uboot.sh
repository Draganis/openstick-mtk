#!/bin/bash
# Offline-only U-Boot diagnostic candidate; no packaging or hardware access.
set -euo pipefail
cd "$(dirname "$0")/.."
rev=3d74bf168618b78567c31b3f4ec96430f3b565c8
src=$PWD/sources/u-boot-mt6735
work=$PWD/sources/u-boot-ufi-local
out=$PWD/build/u-boot-ufi
cross=aarch64-linux-gnu-
test "$(git -C "$src" rev-parse HEAD)" = "$rev"
test -z "$(git -C "$src" status --porcelain)"
if [ ! -d "$work" ]; then
 git -C "$src" worktree add --detach "$work" "$rev"
fi
test "$(git -C "$work" rev-parse HEAD)" = "$rev"
patch=$PWD/patches/uboot-mt6735-dram-init.patch
sdpatch=$PWD/patches/uboot-mt6735-sd-clock-limit.patch
# Accept only the reviewed diffs, independently, for repeatable builds.
for p in "$patch" "$sdpatch"; do
 if git -C "$work" apply --check "$p" 2>/dev/null; then
  git -C "$work" apply "$p"
 else
  git -C "$work" apply --reverse --check "$p"
 fi
done
git -C "$work" diff --no-color HEAD | cmp - <(cat "$patch" "$sdpatch")
git -C "$work" diff --check HEAD
# The only permitted untracked worktree path is our generated DTS copy.
test -z "$(git -C "$work" ls-files --others --exclude-standard | grep -v '^arch/arm/dts/ufi6735w-u-boot.dts$' || true)"
mkdir -p "$out"
cp boards/ufi6735w-u-boot.dts "$work/arch/arm/dts/ufi6735w-u-boot.dts"
cd "$work"
make O="$out" CROSS_COMPILE="$cross" mt6735_defconfig >"$out/config.log" 2>&1
scripts/config --file "$out/.config" \
 --set-str DEFAULT_DEVICE_TREE ufi6735w-u-boot \
 --set-str DEFAULT_FDT_FILE ufi6735w-u-boot.dtb \
 --set-val SYS_MALLOC_LEN 0x800000 \
 --set-val SYS_LOAD_ADDR 0x48000000 \
 --set-val BOOTDELAY -1 \
 -d USE_BOOTCOMMAND -d SYSRESET -d BOOTSTD -d USB \
 -d WATCHDOG_AUTOSTART -d MMC_WRITE -d FAT_WRITE -d EXT4_WRITE \
 -d CMD_MMC_SWRITE -d CMD_BKOPS_ENABLE -d MMC_HW_PARTITIONING \
 -d MMC_UHS_SUPPORT -d MMC_HS400_SUPPORT -d MMC_HS400_ES_SUPPORT \
 -d MMC_HS200_SUPPORT -d CMD_SAVEENV -d CMD_ERASEENV -d EFI_LOADER \
 -e CMD_FAT -e CMD_HASH -e ENV_IS_NOWHERE
make O="$out" CROSS_COMPILE="$cross" olddefconfig >>"$out/config.log" 2>&1
for c in USE_BOOTCOMMAND SYSRESET USB WATCHDOG_AUTOSTART MMC_WRITE FAT_WRITE EXT4_WRITE CMD_SAVEENV CMD_ERASEENV EFI_LOADER; do
 ! grep -q "^CONFIG_${c}=y" "$out/.config" || { echo "unexpected CONFIG_$c"; exit 1; }
done
for c in CMD_FAT CMD_HASH CMD_BOOTI CMD_MMC ENV_IS_NOWHERE ARM64; do
 grep -qx "CONFIG_${c}=y" "$out/.config"
done
grep -qx 'CONFIG_BOOTDELAY=-1' "$out/.config"
make O="$out" CROSS_COMPILE="$cross" -j4 u-boot.bin >"$out/build.log" 2>&1 || { tail -40 "$out/build.log"; exit 1; }
d="$out/dts/dt.dtb"
cmp "$d" "$out/arch/arm/dts/ufi6735w-u-boot.dtb"
test "$(fdtget -t x "$d" /memory reg)" = '48000000 8000000'
test "$(fdtget -t s "$d" /aliases mmc0)" = /soc/mmc@11240000
test "$(fdtget -t s "$d" /soc/mmc@11230000 status)" = disabled
test "$(fdtget -t s "$d" /soc/mmc@11240000 status)" = okay
test "$(fdtget -t u "$d" /soc/mmc@11240000 bus-width)" = 1
test "$(fdtget -t u "$d" /soc/mmc@11240000 max-frequency)" = 400000
python3 - "$out" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1])
b=(p/'u-boot.bin').read_bytes()
d=(p/'dts/dt.dtb').read_bytes()
n=(p/'u-boot-nodtb.bin').read_bytes()
assert b==n+d, "binary does not contain selected DTB"
print("EXACT_DTB_APPEND_OK",len(n),len(d),len(b))
PY
LC_ALL=C "${cross}readelf" -h "$out/u-boot" | grep -E 'Class:|Machine:|Entry point'
"${cross}nm" "$out/u-boot" | grep ' T reset_cpu$'
cd "$out"
sha256sum u-boot.bin dts/dt.dtb .config >SHA256SUMS
sha256sum -c SHA256SUMS
echo OFFLINE_UFI_BUILD_OK
