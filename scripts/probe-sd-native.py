#!/usr/bin/env python3
"""Run returning native SD read payload from verified preloader scratch RAM."""
import argparse,hashlib,pathlib,struct,usb.core,usb.util
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--sectors",type=int,choices=(32,128,256),default=32);args=parser.parse_args()
COUNT=7+args.sectors;LENGTH=COUNT*512
root=pathlib.Path('/home/lacha/opt/mtkclient');image=(root/'mtkclient/payloads/pl.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed'
assert 'Successfully loaded stage2' in (root/'recovery-ufi/plstage-ram-probe.log').read_text(errors='replace')
code=pathlib.Path('build/sd-native/sd-native.bin').read_bytes();assert 0<len(code)<=4096
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000);assert x and x.bus==1 and list(x.port_numbers)==[2,3,2]
ifs=[i for i in x.get_active_configuration() if {e.bEndpointAddress for e in i}>={1,0x81}];assert len(ifs)==1
iface=ifs[0].bInterfaceNumber
if x.is_kernel_driver_active(iface):x.detach_kernel_driver(iface)
usb.util.claim_interface(x,iface)
BASE=0x46011000; SIZE=((8192+LENGTH+4095)//4096)*4096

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
 out=pathlib.Path('build/sd-native');(out/f'original-{x.address}.bin').write_bytes(old)
 test=bytearray(old);test[:len(code)]=code;test[4096:4096+256]=bytes(256);test[8192:8192+LENGTH]=bytes([0xa5])*(LENGTH)
 try:
  write(BASE,test);assert read(BASE,SIZE)==test;guard();print('NATIVE_SD_PAYLOAD_VERIFIED',flush=True)
  runs=[]
  for i in range(2):
   cmd(0x4001,BASE);assert recv(4,60000)==b'\xd0'*4
   res=read(BASE+4096,256);v=struct.unpack_from('<12I',res);print('RESULT',i,*(hex(z) for z in v),flush=True)
   assert v[0]==0x53444f4b and v[1]==0 and v[2]==COUNT and v[10]==1
   data=read(BASE+8192,LENGTH);
   fnv=0x811c9dc5
   for byte in data:fnv=((fnv^byte)*0x01000193)&0xffffffff
   assert fnv==v[11],'CPU/USB checksum mismatch'
   print('CPU_FNV_MATCH',hex(fnv),flush=True)
   (out/f'native-read-{args.sectors}-{i}.bin').write_bytes(data);runs.append(data)
   for j,lba in enumerate((0,2048,2049,2054,2080,17312,32544)):
    assert data[j*512:(j+1)*512]==pathlib.Path(f'build/msdc1-sd/lba-{lba}.bin').read_bytes(),f'Metadata mismatch LBA {lba}'
   assert data[6*512:7*512]==data[7*512:8*512]
   print('NATIVE_SD_READ_OK',len(data),hashlib.sha256(data).hexdigest(),flush=True)
  assert runs[0]==runs[1];print('NATIVE_SD_REPEAT_EXACT',len(runs[0]),flush=True)
 finally:
  guard();write(BASE,old);assert read(BASE,SIZE)==old;guard();print('NATIVE_SD_RAM_RESTORED',flush=True)
finally:usb.util.release_interface(x,iface);usb.util.dispose_resources(x)
