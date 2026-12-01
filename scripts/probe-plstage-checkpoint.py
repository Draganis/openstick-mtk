#!/usr/bin/env python3
"""Checkpointed contiguous RAM transfer with native checksum and verified restoration."""
import argparse, hashlib, pathlib, struct, time, usb.core, usb.util
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--size',type=int,choices=(262144,524288,1044480),default=524288)
args=p.parse_args()
root=pathlib.Path('/home/lacha/opt/mtkclient')
image=(root/'mtkclient/payloads/pl.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed'
assert 'Successfully loaded stage2' in (root/'recovery-ufi/plstage-ram-probe.log').read_text(errors='replace')
code=pathlib.Path('build/ram-exec/ram-checksum.bin').read_bytes()
assert len(code)==80 and code[-4:]==struct.pack('<I',0x4f53544b)
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000)
assert x is not None and x.bus==1 and list(x.port_numbers)==[2,3,2]
ifs=[i for i in x.get_active_configuration() if {e.bEndpointAddress for e in i}>={1,0x81}];assert len(ifs)==1
iface=ifs[0].bInterfaceNumber
if x.is_kernel_driver_active(iface):x.detach_kernel_driver(iface)
usb.util.claim_interface(x,iface)
BASE=0x46011000; START=BASE+4096; SIZE=args.size; STEP=65536

def cmd(*words):
 for w in (0xf00dd00d,*words): assert x.write(1,struct.pack('>I',w),timeout=1000)==4

def recv(n):
 b=bytearray()
 while len(b)<n:
  part=x.read(0x81,n-len(b),timeout=1500);assert len(part);b.extend(part)
 return bytes(b)

def read(a,n=256):
 b=bytearray()
 for off in range(0,n,256):
  length=min(256,n-off);cmd(0x4002,a+off,length);b.extend(recv(length))
 return bytes(b)

def write(a,b):
 for off in range(0,len(b),256):
  part=b[off:off+256];assert len(part)==256
  cmd(0x4000,a+off,256);assert x.write(1,part,timeout=2000)==256;assert recv(4)==b'\xd0'*4

def guard():
 assert read(0x40200000)==image[:256],'Resident code mismatch'

def fnv(data):
 h=0x811c9dc5
 for b in data:h=((h^b)*0x01000193)&0xffffffff
 return h

def native(a,n):
 test=bytearray(code_original);test[:len(code)]=code;test[128:144]=struct.pack('<4I',a,a+n,0,0)
 write(BASE,test);assert read(BASE)==test,'Checksum code upload mismatch'
 cmd(0x4001,BASE);assert recv(4)==b'\xd0'*4
 result=read(BASE);assert result[:136]==test[:136] and result[144:]==test[144:]
 value,marker=struct.unpack_from('<2I',result,136);assert marker==0x4f53544b
 guard();return value

try:
 guard();code_original=read(BASE);assert read(BASE)==code_original
 old=read(START,SIZE);guard()
 backup=pathlib.Path('build/ram-exec')/f'checkpoint-{x.address}-{SIZE}-{time.time_ns()}.bin';backup.write_bytes(old)
 print('BASELINE_BACKUP',backup,hashlib.sha256(old).hexdigest(),flush=True)
 dirty=[]
 pattern=hashlib.shake_256(b'OpenStick contiguous checkpoint v1').digest(SIZE)
 try:
  assert native(START,SIZE)==fnv(old),'Baseline CPU/USB mismatch'
  print('BASELINE_NATIVE_OK',flush=True)
  for off in range(0,SIZE,STEP):
   part=pattern[off:off+STEP];dirty.append((off,len(part)))
   write(START+off,part);guard();assert read(START+off,len(part))==part,'Checkpoint USB mismatch'
   assert native(START+off,len(part))==fnv(part),'Checkpoint native mismatch'
   print('WRITE_CHECKPOINT_OK',off+len(part),SIZE,flush=True)
  n=native(START,SIZE);expected=fnv(pattern)
  print('FINAL_NATIVE',hex(n),'EXPECTED',hex(expected),flush=True);assert n==expected,'Contiguous native checksum mismatch'
  actual=read(START,SIZE);guard();assert actual==pattern,'Final USB comparison mismatch'
  print('CONTIGUOUS_TRANSFER_OK',SIZE,hashlib.sha256(actual).hexdigest(),flush=True)
 finally:
  guard()
  for off,length in reversed(dirty):
   part=old[off:off+length];write(START+off,part);guard();assert read(START+off,length)==part,'Restore checkpoint mismatch'
   print('RESTORE_CHECKPOINT_OK',off,length,flush=True)
  assert native(START,SIZE)==fnv(old),'Restore native checksum mismatch'
  write(BASE,code_original);assert read(BASE)==code_original;guard()
  print('CHECKPOINT_RAM_RESTORED',flush=True)
finally:
 usb.util.release_interface(x,iface);usb.util.dispose_resources(x)
