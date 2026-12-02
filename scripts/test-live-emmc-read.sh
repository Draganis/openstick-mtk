#!/bin/bash
# Known OpenStick lab, strictly read-only selected LBAs. Does not mount eMMC.
set -euo pipefail
cd "$(dirname "$0")/.."
p=build/emmc-read-diagnostics
mkdir -p "$p"
s=(ssh -i "$HOME/.ssh/id_openstick_lab" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=yes -o UserKnownHostsFile="${1:-build/linux-first-boot/pio-clean/known_hosts}" root@10.77.0.2)
"${s[@]}" 'set -e; test "$(cat /sys/block/mmcblk1/device/type)" = MMC; test "$(cat /sys/block/mmcblk1/device/name)" = N9XRMB; test "$(cat /sys/block/mmcblk1/ro)" = 1; test "$(cat /sys/block/mmcblk1/size)" = 3670016; ! grep -q "^/dev/mmcblk1" /proc/mounts; for lba in 1 1482800 1484848; do for i in $(seq 1 16); do busybox dd if=/dev/mmcblk1 iflag=direct bs=512 skip=$lba count=1 status=none; done; done' > "$p/direct512.bin"
"${s[@]}" 'set -e; for lba in 185350 185606; do for i in $(seq 1 16); do busybox dd if=/dev/mmcblk1 iflag=direct bs=4096 skip=$lba count=1 status=none; done; done' > "$p/direct4096.bin"
"${s[@]}" 'set -e; for lba in 1481748 1481749; do for i in $(seq 1 48); do busybox dd if=/dev/mmcblk1 iflag=direct bs=512 skip=$lba count=1 status=none; done; done' > "$p/rom-missing-direct.bin"
python3 - <<'PY'
import pathlib,struct,collections
p=pathlib.Path('build/emmc-read-diagnostics');mark=bytes.fromhex('deadadde')
for n,size,labels,count in [('direct512.bin',512,[1,1482800,1484848],16),('direct4096.bin',4096,[1482800,1484848],16),('rom-missing-direct.bin',512,[1481748,1481749],48)]:
 b=(p/n).read_bytes();assert len(b)==len(labels)*count*size
 for i,lba in enumerate(labels):
  a=[b[j:j+size] for j in range(i*count*size,(i+1)*count*size,size)]
  print(n,lba,'reads',count,'marker_reads',sum(mark in x for x in a),'unique',len(set(a)))
  if size==512 and all(x.startswith(mark) for x in a):
   seq=[struct.unpack_from('<I',x,4)[0] for x in a]
   print('counter range',hex(seq[0]),hex(seq[-1]),'consecutive',all(y==(x+1)&0xffffffff for x,y in zip(seq,seq[1:])))
PY
