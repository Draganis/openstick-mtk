#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
p=build/fat32-test
mkdir -p "$p"
gcc -O2 -Wall -Wextra -Werror -o "$p/read" scripts/test-fat32-read.c
python3 - <<'PY'
import pathlib,struct,hashlib
p=pathlib.Path('build/fat32-test')
with (p/'card.img').open('wb') as f:
 f.truncate(262144*512);m=bytearray(512);m[450]=12;struct.pack_into('<II',m,454,2048,260096);m[510:]=b'\x55\xaa';f.write(m)
(p/'expected.bin').write_bytes(hashlib.shake_256(b'OpenStick FAT32 test').digest(131071))
PY
mkfs.fat -F 32 -s 1 -n OPENSTICK --offset=2048 "$p/card.img" 130048
mcopy -i "$p/card.img@@1048576" "$p/expected.bin" ::TEST.BIN
"$p/read" "$p/card.img" 'TEST    BIN' "$p/actual.bin"
cmp "$p/expected.bin" "$p/actual.bin"
echo HOST_FAT_FILE_EXACT
rc=0; "$p/read" "$p/card.img" 'ABSENT  BIN' "$p/absent.bin" || rc=$?; [[ $rc == 10 ]]
python3 - <<'PY'
import pathlib,struct,shutil
p=pathlib.Path('build/fat32-test');dst=p/'fragmented.img';shutil.copyfile(p/'card.img',dst)
with dst.open('r+b') as f:
 f.seek(2048*512);b=f.read(512);assert b[13]==1;res=struct.unpack_from('<H',b,14)[0];nf=b[16];fs=struct.unpack_from('<I',b,36)[0];data=2048+res+nf*fs
 f.seek(data*512);root=f.read(512);e=next(root[i:i+32] for i in range(0,512,32) if root[i:i+11]==b'TEST    BIN');first=struct.unpack_from('<H',e,26)[0]
 def get(c):f.seek((2048+res)*512+c*4);return struct.unpack('<I',f.read(4))[0]&0xfffffff
 def put(c,n):
  for i in range(nf):f.seek((2048+res+i*fs)*512+c*4);f.write(struct.pack('<I',n))
 old=get(first);nxt=get(old);new=4096;assert first==3 and old==4 and get(new)==0
 f.seek((data+old-2)*512);v=f.read(512);f.seek((data+new-2)*512);f.write(v);put(first,new);put(new,nxt);put(old,0)
shutil.copyfile(dst,p/'cycle.img')
with (p/'cycle.img').open('r+b') as f:
 for i in range(nf):f.seek((2048+res+i*fs)*512+new*4);f.write(struct.pack('<I',first))
PY
"$p/read" "$p/fragmented.img" 'TEST    BIN' "$p/fragmented-out.bin"
cmp "$p/expected.bin" "$p/fragmented-out.bin"; echo FRAGMENTED_FILE_EXACT
rc=0; "$p/read" "$p/cycle.img" 'TEST    BIN' "$p/cycle-out.bin" || rc=$?; [[ $rc == 21 ]]; echo CYCLIC_CHAIN_REJECTED
sha256sum "$p/expected.bin"
