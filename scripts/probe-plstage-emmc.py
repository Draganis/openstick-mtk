#!/usr/bin/env python3
"""Read-only single-sector test for pinned resident pl.bin (not stage2.bin)."""
import hashlib,pathlib,struct,usb.core,usb.util
root=pathlib.Path('/home/lacha/opt/mtkclient')
image=(root/'mtkclient/payloads/pl.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed'
assert 'Successfully loaded stage2' in (root/'recovery-ufi/plstage-ram-probe.log').read_text(errors='replace')
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000)
assert x is not None and x.bus==1 and list(x.port_numbers)==[2,3,2]
ifs=[i for i in x.get_active_configuration() if {e.bEndpointAddress for e in i}>={1,0x81}];assert len(ifs)==1
iface=ifs[0].bInterfaceNumber
if x.is_kernel_driver_active(iface):x.detach_kernel_driver(iface)
usb.util.claim_interface(x,iface)
def cmd(*words):
 for w in (0xf00dd00d,*words): assert x.write(1,struct.pack('>I',w),timeout=1000)==4
def recv(n,timeout=1500):
 b=bytearray()
 while len(b)<n:
  part=x.read(0x81,n-len(b),timeout=timeout);assert len(part);b.extend(part)
 return bytes(b)
def guard():
 cmd(0x4002,0x40200000,256);assert recv(256)==image[:256]
try:
 guard();cmd(0x6000);ack=recv(4,5000);print('EMMC_INIT_ACK',ack.hex(),flush=True);assert ack==b'\xd1'*4
 guard()
 # pl.bin disassembly at 0x2fa: exactly one LBA argument, one 512-byte result.
 # No partition-switch/write/erase command, no sector-count argument.
 for lba in (1,1):
  cmd(0x1000,lba);data=recv(512,5000)
  print('SECTOR',lba,'sha256',hashlib.sha256(data).hexdigest(),'GPT',data[:8]==b'EFI PART',flush=True)
  assert data[:8]==b'EFI PART','GPT header not returned; stop without sending further commands'
  if 'first' in locals():assert data==first
  first=data
 guard();print('PLSTAGE_GPT_READ_OK',flush=True)
finally:
 usb.util.release_interface(x,iface);usb.util.dispose_resources(x)
