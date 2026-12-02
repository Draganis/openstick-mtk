#!/usr/bin/env python3
"""Validate captured local BTIF loopback; never communicates with hardware."""
import argparse, pathlib, re, struct
p=argparse.ArgumentParser(description=__doc__);p.add_argument('log',type=pathlib.Path);a=p.parse_args()
s=a.log.read_text();rows=re.findall(r'openstick BTIF loop byte (\d+) tx=([0-9a-f]{2}) rx=([0-9a-f]{2})',s)[-86:]
assert len(rows)==86 and all(int(i)==j and x==y for j,(i,x,y) in enumerate(rows))
b=bytes(int(y,16) for i,x,y in rows);assert b[:8]==bytes.fromhex('00ff55aa1234807f')
for i,address in enumerate((0x80000008,0x80000000,0x80000004)):
 f=b[8+26*i:8+26*(i+1)];assert f[:12]==bytes.fromhex('804014000108100002010001');assert struct.unpack_from('<III',f,12)==(address,0,0xffff) and f[-2:]==b'\0\0';print('STP_FRAME_LOOPBACK_OK',hex(address),f.hex())
assert 'openstick BTIF loopback result=0' in s
print('BTIF_BYTES_EXACT',len(b))
