#!/usr/bin/env python3
"""Independent PyUSB transport for legacy DA read-only flash requests."""
import hashlib,pathlib,struct,usb.core,usb.util
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000)
assert x is not None and x.bus==1 and list(x.port_numbers)==[2,3,2]
assert {e.bEndpointAddress for e in x.get_active_configuration()[(0,0)]}=={1,0x81}
if x.is_kernel_driver_active(0):x.detach_kernel_driver(0)
usb.util.claim_interface(x,0)
def send(b):assert x.write(1,b,timeout=2000)==len(b)
def recv(n):
 b=bytearray(); empty=0
 while len(b)<n:
  v=x.read(0x81,n-len(b),timeout=3000)
  if not len(v):
   empty+=1;assert empty<=4,"Repeated empty USB packets";continue
  b.extend(v)
 return bytes(b)
def ack():assert recv(1)==b'\x5a'
def read(a,n,packet):
 send(b'\xd6');send(b'\x0c');send(b'\x02');send(struct.pack('>Q',a));send(struct.pack('>Q',n));send(struct.pack('>I',packet));ack()
 b=bytearray()
 while len(b)<n:
  v=recv(min(packet,n-len(b)));c=struct.unpack('>H',recv(2))[0];assert sum(v)&65535==c,'DA checksum mismatch';b.extend(v);send(b'\x5a')
 return bytes(b)
try:
 # The previously verified regular DA register read identifies the session.
 send(b'\x7a');send(struct.pack('>I',0x44000000));assert recv(4)==b'R<<<';ack()
 send(b'\x60');ack();send(b'\x08');ack()
 out=pathlib.Path('build/direct-da-read');out.mkdir(exist_ok=True,parents=True)
 for a in (0x1d80000,0x1d90000,0x2d80000,0x2d90000):
  for packet in (65536,4096,512):
   samples=[]
   for i in range(2):
    b=read(a,65536,packet);(out/f'{a:08x}-{packet}-{i}.bin').write_bytes(b);samples.append(b)
   print('DIRECT_READ',hex(a),packet,'DIFF',sum(u!=v for u,v in zip(*samples)),'SHA',hashlib.sha256(samples[0]).hexdigest(),flush=True)
finally:
 usb.util.release_interface(x,0);usb.util.dispose_resources(x)
