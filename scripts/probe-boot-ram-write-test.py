#!/usr/bin/env python3
"""Reversible CPU word checks of explicit provisional boot RAM ranges."""
import hashlib,pathlib,struct,usb.core,usb.util
root=pathlib.Path('/home/lacha/opt/mtkclient');image=(root/'mtkclient/payloads/pl.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed'
assert 'Successfully loaded stage2' in (root/'recovery-ufi/plstage-ram-probe.log').read_text(errors='replace')
code=pathlib.Path('build/ram-exec/ram-native-test.bin').read_bytes();assert len(code)<=192 and code[-4:]==struct.pack('<I',0x4f53544b)
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000);assert x and x.bus==1 and list(x.port_numbers)==[2,3,2]
ifs=[i for i in x.get_active_configuration() if {e.bEndpointAddress for e in i}>={1,0x81}];assert len(ifs)==1
iface=ifs[0].bInterfaceNumber
if x.is_kernel_driver_active(iface):x.detach_kernel_driver(iface)
usb.util.claim_interface(x,iface);BASE=0x46011000

def cmd(*words):
 for w in (0xf00dd00d,*words):assert x.write(1,struct.pack('>I',w),timeout=1000)==4

def recv(n,timeout=2000):
 b=bytearray()
 while len(b)<n:
  v=x.read(0x81,n-len(b),timeout=timeout);assert len(v);b.extend(v)
 return bytes(b)

def read(a):cmd(0x4002,a,256);return recv(256)
def write(a,b):
 assert len(b)==256;cmd(0x4000,a,256);assert x.write(1,b,timeout=2000)==256;assert recv(4)==b'\xd0'*4

def guard():assert read(0x40200000)==image[:256]
try:
 guard();old=read(BASE);assert read(BASE)==old
 try:
  for start,size in ((0x48000000,0x1320000),(0x4a000000,0x1b8000),(0x4a200000,0x4000)):
   for off in range(0,size,0x100000):
    n=min(0x100000,size-off);a=start+off;test=bytearray(old);test[:len(code)]=code;struct.pack_into('<7I',test,192,a,a+n,0,0,0,0,0)
    write(BASE,test);assert read(BASE)==test;cmd(0x4001,BASE);assert recv(4,30000)==b'\xd0'*4
    v=read(BASE);err,rest,first,words,mark=struct.unpack_from('<5I',v,200);assert mark==0x4f53544b and words==n//4
    print('RAM_WORD_TEST',hex(a),n,'errors',err,'restore_errors',rest,'first',hex(first),flush=True);assert err==rest==0;guard()
  print('BOOT_RAM_WORD_TEST_OK',flush=True)
 finally:
  guard();write(BASE,old);assert read(BASE)==old;guard();print('BOOT_RAM_CODE_RESTORED',flush=True)
finally:usb.util.release_interface(x,iface);usb.util.dispose_resources(x)
