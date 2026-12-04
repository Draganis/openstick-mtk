#!/bin/bash
# Prepare files for a working, independently qualified ARM32 U-Boot.
# Host-only: no access to USB, block devices, preloader or flash.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
k=$root/build/mt6735-a32-diagnostic
u=$root/build/u-boot-ufi-a32
(cd "$k"; sha256sum -c SHA256SUMS)
(cd "$u"; sha256sum -c SHA256SUMS)
for opt in HUSH_PARSER HASH_VERIFY CMD_BOOTZ CMD_FAT CMD_MMC CMD_SOURCE; do
 grep -qx "CONFIG_${opt}=y" "$u/.config"
done
grep -qx 'CONFIG_BOOTDELAY=-1' "$u/.config"
for opt in USE_BOOTCOMMAND MMC_WRITE FAT_WRITE EXT4_WRITE CMD_SAVEENV; do
 ! grep -qx "CONFIG_${opt}=y" "$u/.config"
done
umask 077
mkdir -p build/sd-staging-a32
out=$(mktemp -d "$root/build/sd-staging-a32/bundle.XXXXXXXX")
mkdir "$out/A32"
install -m 600 "$k/arch/arm/boot/zImage" "$out/A32/ZIMAGE"
install -m 600 "$k/initramfs-a32.cpio.gz" "$out/A32/INITRD.GZ"
install -m 600 "$k/board-a32.dtb" "$out/A32/BOARD.DTB"
gzip -t "$out/A32/INITRD.GZ"
python3 - "$out" <<'PY'
from pathlib import Path
import hashlib, struct, sys
p=Path(sys.argv[1])/'A32'
z=(p/'ZIMAGE').read_bytes()
assert struct.unpack_from('<I',z,0x24)[0]==0x016f2818
assert (p/'BOARD.DTB').read_bytes()[:4]==bytes.fromhex('d00dfeed')
lines=[
 '# Conventional U-Boot SD boot only; not a preloader recovery script.',
 'if test "${a32_ready}" != yes; then',
 '  echo ARM32 boot refused: runtime layout not confirmed',
 '  exit 1',
 'fi',
 'if test -z "${a32_sdpart}" || test -z "${kernel_addr_r}" || test -z "${ramdisk_addr_r}" || test -z "${fdt_addr_r}"; then',
 '  echo ARM32 boot refused: required environment missing',
 '  exit 1',
 'fi',
]
for file, addr in [('ZIMAGE','kernel_addr_r'),('INITRD.GZ','ramdisk_addr_r'),('BOARD.DTB','fdt_addr_r')]:
 b=(p/file).read_bytes()
 length=format(len(b),'x')
 digest=hashlib.sha256(b).hexdigest()
 address='${'+addr+'}'
 lines += [
  'if fatload mmc ${a32_sdpart} '+address+' /A32/'+file+' '+length+' && test "${filesize}" = '+length+' && hash -v sha256 '+address+' ${filesize} '+digest+'; then',
  '  echo '+file+' verified',
  'else',
  '  echo '+file+' load or integrity check failed',
  '  exit 1',
  'fi',
 ]
lines += ['echo Launching verified ARM32 Linux',
          'bootz ${kernel_addr_r} ${ramdisk_addr_r}:'+format((p/'INITRD.GZ').stat().st_size,'x')+' ${fdt_addr_r}',
          'echo bootz returned unexpectedly','exit 1']
(p/'boot.cmd').write_text('\n'.join(lines)+'\n')
PY
"$u/tools/mkimage" -A arm -O linux -T script -C none -n 'OpenStick A32 SD boot' -d "$out/A32/boot.cmd" "$out/A32/BOOT.SCR"
# Verify the legacy script container, both CRCs and exact script payload.
python3 - "$out/A32" <<'PY'
from pathlib import Path
import struct,sys,zlib
p=Path(sys.argv[1])
b=(p/'BOOT.SCR').read_bytes()
magic,hcrc,t,size,load,entry,dcrc=struct.unpack_from('>7I',b)
assert magic==0x27051956 and b[29]==2 and b[30]==6
assert len(b)==64+size
header=bytearray(b[:64]);header[4:8]=bytes(4)
assert zlib.crc32(header)==hcrc
assert zlib.crc32(b[64:])==dcrc
n,zero=struct.unpack_from('>II',b,64)
assert zero==0 and b[72:72+n]==(p/'boot.cmd').read_bytes()
print('UBOOT_SCRIPT_CONTAINER_OK')
PY
cat > "$out/README.txt" <<'TXT'
Offline ARM32 SD bundle; not a recovery or flash image.
A32/ contains kernel, initramfs, DTB and a conventional U-Boot script.
Requires an already working ARM32 U-Boot with Hush and hash -v.
Do not overwrite the existing ARM64 SD files or start automatically.
No physical RAM load addresses or partition selection are qualified yet.
Before use, independently qualify the runtime memory layout (including
U-Boot relocation/stack, decompression, DT growth, initramfs and script
buffer), identify the SD controller/partition, and set the standard
kernel_addr_r, ramdisk_addr_r, fdt_addr_r and a32_sdpart variables.
The a32_ready flag is a manual confirmation of those prerequisites,
not an automatic memory safety check. Hashes check integrity, not origin.
Autoboot remains disabled. No hardware writes or preloader operations
are performed by the host preparation script.
TXT
(cd "$out"; sha256sum A32/ZIMAGE A32/INITRD.GZ A32/BOARD.DTB A32/boot.cmd A32/BOOT.SCR > SHA256SUMS; sha256sum -c SHA256SUMS)
printf 'A32_SD_BUNDLE_OK %s\n' "$out"
