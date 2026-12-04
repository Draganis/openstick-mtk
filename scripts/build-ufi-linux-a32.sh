#!/bin/bash
# Offline-only ARM32 Linux build. Never communicates with the physical device.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
src=$root/sources/linux
out=$root/build/mt6735-a32-diagnostic
cross=arm-linux-gnueabihf-
test "$(git -C "$src" rev-parse HEAD)" = a62a3e8f93c1f1d047167c6944339732ffa38f54
test -z "$(git -C "$src" status --porcelain)"
mkdir -p "$out"
cp configs/mt6735-a32-diagnostic.config "$out/.config"
make -C "$src" O="$out" ARCH=arm CROSS_COMPILE="$cross" olddefconfig
for c in MMU ARCH_MEDIATEK CPU_V7 ARM_THUMB AEABI VFP BINFMT_ELF ARM_ARCH_TIMER ARM_GIC COMMON_CLK_MT6735 PINCTRL_MT6735 USB_MUSB_MEDIATEK MUSB_PIO_ONLY USB_CONFIGFS_ACM USB_CONFIGFS_ECM MMC_MTK MTK_PMIC_WRAP REGULATOR_MT6328 BLK_DEV_INITRD PM_SLEEP MODULES; do
 grep -qx "CONFIG_${c}=y" "$out/.config"
done
! grep -qx CONFIG_SMP=y "$out/.config"
make -C "$src" O="$out" ARCH=arm CROSS_COMPILE="$cross" -j"${JOBS:-6}" zImage
cp "$out/vmlinux.symvers" "$out/Module.symvers"
# Derive a separate candidate from the exact previous qualified handoff DTB.
printf '%s  %s\n' 9f1fadb7f3edb399695f801434651eb2c149d72731a9dfc9154888c7f9b4082f build/linux-first-boot/board.dtb | sha256sum -c -
cp build/linux-first-boot/board.dtb "$out/board-a32.dtb"
fdtput -d "$out/board-a32.dtb" /chosen linux,initrd-start
fdtput -d "$out/board-a32.dtb" /chosen linux,initrd-end
fdtput -t s "$out/board-a32.dtb" / model 'HiLAN UFI6735W V1.1 (AArch32 diagnostic candidate)'
test "$(fdtget -t x "$out/board-a32.dtb" /memory@48000000 reg)" = '0 48000000 0 8000000'
for n in 11230000 11240000; do
 test "$(fdtget -t s "$out/board-a32.dtb" /soc/mmc@$n status)" = disabled
done
python3 - "$out" <<'PY'
from pathlib import Path
import struct,sys
p=Path(sys.argv[1])
z=(p/'arch/arm/boot/zImage').read_bytes()
e=(p/'vmlinux').read_bytes()[:64]
assert struct.unpack_from('<I',z,0x24)[0]==0x016f2818
assert e[:6]==b'\x7fELF\x01\x01' and struct.unpack_from('<H',e,18)[0]==40
print('A32_KERNEL_OFFLINE_OK',len(z))
PY
cd "$out"
sha256sum arch/arm/boot/zImage arch/arm/boot/Image board-a32.dtb .config >SHA256SUMS.kernel
sha256sum -c SHA256SUMS.kernel
