#!/usr/bin/env python3
"""Load fixed Linux candidates into tested volatile destinations; never jump."""
import argparse,hashlib,pathlib,struct,usb.core,usb.util,time
p=argparse.ArgumentParser(description=__doc__);p.add_argument('file',choices=('BOARD.DTB','INITRD.GZ','KERNEL.BIN','PIO.BIN'));p.add_argument('--offset',type=lambda x:int(x,0),default=0);p.add_argument('--length',type=lambda x:int(x,0),default=0);a=p.parse_args()
root=pathlib.Path('/home/lacha/opt/mtkclient');image=(root/'mtkclient/payloads/pl.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed'
assert 'Successfully loaded stage2' in (root/'recovery-ufi/plstage-ram-probe.log').read_text(errors='replace')
code=pathlib.Path('build/boot-ram/load.bin').read_bytes();assert 0<len(code)<=4096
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
 name=a.file;sel,dest={'BOARD.DTB':(1,0x4a200000),'INITRD.GZ':(2,0x4a000000),'KERNEL.BIN':(3,0x48000000),'PIO.BIN':(4,0x48000000)}[name]
 data=(pathlib.Path('build/sd-staging')/name).read_bytes();off=a.offset;n=a.length or len(data)-off
 assert 0<=off<len(data) and 0<n<=2097152 and off+n<=len(data)
 expected=data[off:off+n];h=0x811c9dc5
 for b in expected:h=((h^b)*0x01000193)&0xffffffff
 test=bytearray(old);test[:len(code)]=code;test[4096:4352]=bytes(256);struct.pack_into('<3I',test,4096+128,sel,off,n)
 try:
  write(BASE,test);assert read(BASE,SIZE)==test;guard();t=time.monotonic()
  cmd(0x4001,BASE);assert recv(4,60000)==b'\xd0'*4
  v=struct.unpack_from('<19I',read(BASE+4096,256));print('BOOT_LOAD_RESULT',name,off,n,*(hex(z) for z in v),'seconds',round(time.monotonic()-t,2),flush=True)
  assert v[0]==0x53444f4b and v[1]==v[18]==0 and v[2]==n and v[17]==len(data) and v[10]==1 and v[11]==h
  # Independent USB readback of first/last 256-byte samples (align final read).
  assert read(dest+off,256)==expected[:256]
  last=(n-256)&~255;assert read(dest+off+last,256)==expected[last:last+256]
  print('BOOT_LOAD_VERIFIED',name,hex(dest+off),n,hex(h),flush=True)
 finally:
  guard();write(BASE,old);assert read(BASE,SIZE)==old;guard();print('BOOT_LOAD_SCRATCH_RESTORED',flush=True)
finally:usb.util.release_interface(x,iface);usb.util.dispose_resources(x)
