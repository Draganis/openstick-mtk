#!/usr/bin/env python3
"""Read candidate device names from retained DRAM after a terminal deferred probe trace.
The linear-map base is provisional; addresses and names are not definitive.
"""
import argparse,pathlib,serial,struct,re
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--already-synced',action='store_true');args=p.parse_args()
base=pathlib.Path('/sys/bus/usb/devices/1-2.3.2');assert (base/'idVendor').read_text().strip()=='0e8d' and (base/'idProduct').read_text().strip()=='0003'
ttys=[x for x in pathlib.Path('/sys/class/tty').glob('ttyACM*') if '1-2.3.2:' in str(x.resolve())];assert len(ttys)==1
with serial.Serial('/dev/'+ttys[0].name,115200,timeout=1,write_timeout=1,exclusive=True) as s:
 def exact(n):
  b=s.read(n);assert len(b)==n;return b
 def echo(b):s.write(b);assert exact(len(b))==b
 if not args.already_synced:
  for v in (0xa0,0x0a,0x50,0x05):s.write(bytes([v]));assert exact(1)==bytes([v^255])
 def rd(a,n):
  assert a%4==0 and 1<=n<=64 and (0x48000000<=a and a+n*4<=0x50000000 or a in (0x21f300,0x21f380))
  echo(b'\xd1');echo(struct.pack('>I',a));echo(struct.pack('>I',n));assert struct.unpack('>H',exact(2))[0]<=255;v=exact(4*n);assert struct.unpack('>H',exact(2))[0]<=255;return b''.join(v[i:i+4][::-1] for i in range(0,len(v),4))
 def stable(a,n):
  b=rd(a,n);assert rd(a,n)==b;return b
 b=stable(0x21f300,32);assert struct.unpack_from('<QQ',b,32) in ((0x5e004f53,0xffff8000805b932c),(0x5e004f53,0xffff8000805b9330),(0x5e004f53,0xffff8000805b92dc))
 c=stable(0x21f380,32);n,r,t=struct.unpack_from('<III',c);assert 2<=(t&0x7fffffff)<=6 and 0<=r<=n<=6 and n-r in (0,1)
 entries=struct.unpack_from('<6Q',c,32);returns=struct.unpack_from('<6Q',c,80);assert entries[:r]==returns[:r]
 def phys(v):
  if 0xffff000008000000<=v<0xffff000010000000:return v-0xffff000000000000+0x40000000
  return None
 for i,v in enumerate(entries[:n]):
  a=phys(v);name=b''
  if a is not None and not a%4:
   ptr=struct.unpack_from('<Q',stable(a,16))[0];addr=phys(ptr)
   if addr is not None:
    off=addr%4;name=stable(addr-off,16)[off:].split(b'\0')[0]
  print('DEVICE_NAME_CANDIDATE',i+1,hex(v),repr(name),'returned',i<r,flush=True)
