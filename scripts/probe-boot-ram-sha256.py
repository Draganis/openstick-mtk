#!/usr/bin/env python3
"""Compute native SHA256 over all three staged boot images."""
import argparse,hashlib,pathlib,struct,usb.core,usb.util,time
p=argparse.ArgumentParser(description=__doc__);p.add_argument("--pio-kernel",action="store_true");args=p.parse_args()
root=pathlib.Path('/home/lacha/opt/mtkclient');image=(root/'mtkclient/payloads/pl.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed'
assert 'Successfully loaded stage2' in (root/'recovery-ufi/plstage-ram-probe.log').read_text(errors='replace')
code=pathlib.Path('build/boot-ram/sha256-pio.bin' if args.pio_kernel else 'build/boot-ram/sha256.bin').read_bytes();assert 0<len(code)<=4096
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000);assert x and x.bus==1 and list(x.port_numbers)==[2,3,2]
ifs=[i for i in x.get_active_configuration() if {e.bEndpointAddress for e in i}>={1,0x81}];assert len(ifs)==1
iface=ifs[0].bInterfaceNumber
if x.is_kernel_driver_active(iface):x.detach_kernel_driver(iface)
usb.util.claim_interface(x,iface)
BASE=0x46011000; SIZE=8192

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
 test=bytearray(old);test[:len(code)]=code;test[4096:4352]=bytes(256)
 try:
  write(BASE,test);assert read(BASE,SIZE)==test;guard()
  cmd(0x4001,BASE);assert recv(4,60000)==b'\xd0'*4
  v=struct.unpack_from('<26I',read(BASE+4096,256));assert v[:2]==(0x53484132,3)
  for i,name in enumerate(('PIO.BIN' if args.pio_kernel else 'KERNEL.BIN','INITRD.GZ','BOARD.DTB')):
   digest=''.join(f'{z:08x}' for z in v[2+i*8:10+i*8]);expected=hashlib.sha256((pathlib.Path('build/sd-staging')/name).read_bytes()).hexdigest()
   print('BOOT_RAM_SHA256',name,digest,flush=True);assert digest==expected
  print('ALL_BOOT_IMAGES_SIMULTANEOUSLY_VERIFIED',flush=True)
 finally:
  guard();write(BASE,old);assert read(BASE,SIZE)==old;guard();print('RAM_AUDIT_SCRATCH_RESTORED',flush=True)
finally:usb.util.release_interface(x,iface);usb.util.dispose_resources(x)
