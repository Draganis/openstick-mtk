#!/usr/bin/env python3
"""Volatile warm-reset AArch64 round-trip; no storage writes. May lose current session."""
import argparse,hashlib,pathlib,struct,usb.core,usb.util,time
p=argparse.ArgumentParser(description=__doc__);p.add_argument("--a32-only",action="store_true");args=p.parse_args()
root=pathlib.Path('/home/lacha/opt/mtkclient');image=(root/'mtkclient/payloads/pl.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed'
assert 'Successfully loaded stage2' in (root/'recovery-ufi/plstage-ram-probe.log').read_text(errors='replace')

x=usb.core.find(idVendor=0xe8d,idProduct=0x2000);assert x and x.bus==1 and list(x.port_numbers)==[2,3,2]
ifs=[i for i in x.get_active_configuration() if {e.bEndpointAddress for e in i}>={1,0x81}];assert len(ifs)==1
iface=ifs[0].bInterfaceNumber
if x.is_kernel_driver_active(iface):x.detach_kernel_driver(iface)
usb.util.claim_interface(x,iface)
BASE=0x0021f000; SIZE=0x400

def cmd(*words):
 for w in (0xf00dd00d,*words):assert x.write(1,struct.pack('>I',w),timeout=1000)==4

def recv(n,timeout=2000):
 b=bytearray()
 while len(b)<n:
  v=x.read(0x81,n-len(b),timeout=timeout);assert len(v);b.extend(v)
 return bytes(b)

def read(a,n):
 b=bytearray()
 for off in range(0,n,256):
  length=min(256,n-off);cmd(0x4002,a+off,length);b.extend(recv(length))
 return bytes(b)

def write(a,b):
 assert len(b)%256==0
 for off in range(0,len(b),256):
  cmd(0x4000,a+off,256);assert x.write(1,b[off:off+256],timeout=2000)==256;assert recv(4)==b'\xd0'*4

def guard():assert read(0x40200000,256)==image[:256]
try:
 guard();old=read(BASE,SIZE);assert read(BASE,SIZE)==old
 out=pathlib.Path('build/sram-probe');(out/f'roundtrip-original-{x.address}-{time.time_ns()}.bin').write_bytes(old)
 test=bytearray(old)
 for name,off in ((('warm-reset-a32-only',0),('warm-reset-resume-a32',0x200)) if args.a32_only else (('warm-reset-roundtrip-a32',0),('warm-reset-roundtrip-a64',0x100),('warm-reset-resume-a32',0x200))):
  code=(out/(name+'.bin')).read_bytes();assert 0<len(code)<=256;test[off:off+len(code)]=code
 test[0x300:0x400]=bytes(256)
 try:
  write(BASE,test);assert read(BASE,SIZE)==test;guard();print('WARM_RESET_PAYLOADS_VERIFIED',flush=True)
  cmd(0x4001,BASE);assert recv(4,8000)==b'\xd0'*4;print('WARM_RESET_RETURN_ACK',flush=True)
  v=struct.unpack_from('<19I',read(BASE+0x300,256));print('ROUNDTRIP_RESULT',hex(v[14]),hex(v[15]),hex(v[16]),hex(v[17]),hex(v[18]),flush=True)
  assert v[18]==0x41333221
  if args.a32_only:assert v[14]==0
  else:assert v[14]==0x41363421 and v[15]==12
  guard();print('SRAM_WARM_RESET_OK', 'A32' if args.a32_only else 'A64',flush=True)
 finally:
  guard();write(BASE,old);assert read(BASE,SIZE)==old;guard();print('ROUNDTRIP_SCRATCH_RESTORED',flush=True)
finally:usb.util.release_interface(x,iface);usb.util.dispose_resources(x)
