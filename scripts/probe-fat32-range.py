#!/usr/bin/env python3
"""Verify chunked native FAT32 loads of Linux candidates; preserve scratch RAM."""
import argparse,hashlib,pathlib,struct,usb.core,usb.util,time
p=argparse.ArgumentParser(description=__doc__);args=p.parse_args()
root=pathlib.Path('/home/lacha/opt/mtkclient');image=(root/'mtkclient/payloads/pl.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed'
assert 'Successfully loaded stage2' in (root/'recovery-ufi/plstage-ram-probe.log').read_text(errors='replace')
code=pathlib.Path('build/fat32-test/native.bin').read_bytes();assert 0<len(code)<=4096
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000);assert x and x.bus==1 and list(x.port_numbers)==[2,3,2]
ifs=[i for i in x.get_active_configuration() if {e.bEndpointAddress for e in i}>={1,0x81}];assert len(ifs)==1
iface=ifs[0].bInterfaceNumber
if x.is_kernel_driver_active(iface):x.detach_kernel_driver(iface)
usb.util.claim_interface(x,iface)
BASE=0x46011000; SIZE=8192+262144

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
 out=pathlib.Path('build/fat32-test');backup=out/f'range-original-{x.address}-{time.time_ns()}.bin';backup.write_bytes(old)
 test=bytearray(old);test[:len(code)]=code;test[4096:4352]=bytes(256)
 try:
  write(BASE,test[:8192]);assert read(BASE,8192)==test[:8192];guard()
  staging=pathlib.Path('build/sd-staging')
  for sel,name in ((1,'BOARD.DTB'),(2,'INITRD.GZ'),(3,'KERNEL.BIN')):
   expected=(staging/name).read_bytes();size=len(expected)
   ranges=[(off,min(262144,size-off)) for off in range(0,size,262144)] if sel!=3 else [(0,65536),(size//2,65536),(size-65536,65536)]
   full=bytearray()
   for off,n in ranges:
    page=bytearray(256);struct.pack_into('<3I',page,128,sel,off,n);write(BASE+4096,page);assert read(BASE+4096,256)==page
    cmd(0x4001,BASE);assert recv(4,60000)==b'\xd0'*4
    v=struct.unpack_from('<19I',read(BASE+4096,256));print('RANGE_STATUS',name,off,n,*(hex(z) for z in v),flush=True)
    assert v[0]==0x53444f4b and v[1]==v[18]==0 and v[2]==n and v[17]==size and v[10]==1
    assert v[12:16]==(2048,32544,32,2)
    actual=read(BASE+8192,(n+255)&~255)[:n];assert actual==expected[off:off+n]
    h=0x811c9dc5
    for b in actual:h=((h^b)*0x01000193)&0xffffffff
    assert h==v[11];full.extend(actual);print('RANGE_EXACT',name,off,n,hashlib.sha256(actual).hexdigest(),flush=True)
   if sel!=3:
    assert full==expected;print('FULL_FILE_EXACT',name,size,hashlib.sha256(full).hexdigest(),flush=True)
 finally:
  guard();write(BASE,old);assert read(BASE,SIZE)==old;guard();print('RANGE_RAM_RESTORED',flush=True)
finally:usb.util.release_interface(x,iface);usb.util.dispose_resources(x)
