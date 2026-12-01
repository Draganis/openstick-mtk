#!/usr/bin/env python3
"""Read CPU reset state with a returning RAM-only payload."""
import hashlib,pathlib,struct,usb.core,usb.util
root=pathlib.Path('/home/lacha/opt/mtkclient')
image=(root/'mtkclient/payloads/pl.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed'
assert 'Successfully loaded stage2' in (root/'recovery-ufi/plstage-ram-probe.log').read_text(errors='replace')
code=pathlib.Path('build/aarch64-probe/regtest.bin').read_bytes()
assert len(code)<=192
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000)
assert x is not None and x.bus==1 and list(x.port_numbers)==[2,3,2]
ifs=[i for i in x.get_active_configuration() if {e.bEndpointAddress for e in i}>={1,0x81}];assert len(ifs)==1
iface=ifs[0].bInterfaceNumber
if x.is_kernel_driver_active(iface):x.detach_kernel_driver(iface)
usb.util.claim_interface(x,iface)
BASE=0x46011000

def cmd(*words):
 for w in (0xf00dd00d,*words): assert x.write(1,struct.pack('>I',w),timeout=1000)==4

def recv(n):
 b=bytearray()
 while len(b)<n:
  part=x.read(0x81,n-len(b),timeout=1500);assert len(part);b.extend(part)
 return bytes(b)

def read(a):
 cmd(0x4002,a,256);return recv(256)

def write(a,b):
 assert len(b)==256
 cmd(0x4000,a,256);assert x.write(1,b,timeout=2000)==256;assert recv(4)==b'\xd0'*4
try:
 assert read(0x40200000)==image[:256]
 original=read(BASE);assert read(BASE)==original
 pathlib.Path('build/ram-exec/cpu-info-original.bin').write_bytes(original)
 test=bytearray(original);test[:len(code)]=code;test[192:224]=bytes(32)
 # Restore only while resident protocol is still verified.
 try:
  write(BASE,test);assert read(BASE)==test
  print('CUSTOM_CODE_READBACK_OK',flush=True)
  cmd(0x4001,BASE);assert recv(4)==b'\xd0'*4,'Jump return ACK missing'
  print('CUSTOM_CODE_RETURN_ACK',flush=True)
  actual=read(BASE)
  assert actual[:192]==test[:192] and actual[224:]==test[224:],'Unexpected memory changes'
  v=struct.unpack_from('<8I',actual,192);assert v[6]==0x52454721
  print('RESET_REGISTER_TEST',*(f'{k}={z:#010x}' for k,z in zip(('VECTOR_ORIG','VECTOR_TEST','VECTOR_RESTORED','RMR_ORIG','RMR_TEST','RMR_RESTORED','MARK','UNUSED'),v)),flush=True)
  assert read(0x40200000)==image[:256]
 finally:
  assert read(0x40200000)==image[:256],'Resident code mismatch; restore aborted'
  write(BASE,original);assert read(BASE)==original
  print('CUSTOM_CODE_RAM_RESTORED',flush=True)
finally:
 usb.util.release_interface(x,iface);usb.util.dispose_resources(x)
