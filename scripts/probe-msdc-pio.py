#!/usr/bin/env python3
"""Read selected eMMC sectors via MSDC0 PIO, using DA only as register transport."""
import hashlib,pathlib,struct,time,usb.core,usb.util
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000)
assert x is not None and x.bus==1 and list(x.port_numbers)==[2,3,2]
assert {e.bEndpointAddress for e in x.get_active_configuration()[(0,0)]}=={1,0x81}
usb.util.claim_interface(x,0)
def send(b):assert x.write(1,b,timeout=1000)==len(b)
def recv(n):
 b=bytes(x.read(0x81,n,timeout=1000));assert len(b)==n;return b
def ack():assert recv(1)==b'\x5a'
def read(a):
 send(b'\x7a');send(struct.pack('>I',a));v=struct.unpack('>I',recv(4))[0];ack();return v
base=0x11230000
CFG,INT,INTEN,FIFO,RX,SDCFG,CMD,ARG,STS,RESP,BLK,DMA=(0,12,16,20,28,48,52,56,60,64,80,156)
def r(off):return read(base+off)
def w(off,val):
 assert off in (INT,INTEN,SDCFG,CMD,ARG,BLK)
 if off==CMD:assert val==0x02000891  # CMD17, R1, one 512-byte block, read
 send(b'\x7b');send(struct.pack('>I',base+off));send(struct.pack('>I',val));ack()
def wait(test,seconds=2):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  v=test()
  if v:return v
 raise TimeoutError('Controller polling timed out')
LBAS=(1,0x1d80000//512,0x1d90000//512,0x2d80000//512,0x2d90000//512,0x1d86000//512,0x1d87000//512,0x2d86000//512,0x2d87000//512,0x6005000//512,0x6505000//512)
def sector(lba):
 assert lba in LBAS
 assert r(STS)&3==0 and r(DMA)&1==0 and r(FIFO)&0x00ff00ff==0
 w(INT,0xd700);w(BLK,1);w(ARG,lba*512);w(CMD,0x02000891)
 st=wait(lambda:r(INT)&0x700);response=r(RESP);print('CMD17',hex(lba),'byte_arg',hex(lba*512),'int',hex(st),'R1',hex(response),flush=True)
 assert not response&0xfdffa080,'Card reports R1 error'
 assert st&0x700==0x100,'Command error'
 w(INT,0x100);out=bytearray()
 def ready():
  st=r(INT);assert not st&0xc000,f'Data error {st:#x}'
  return r(FIFO)&255
 while len(out)<512:
  n=wait(ready);assert n%4==0 and n<=128
  for _ in range(min(n,512-len(out))//4):out.extend(struct.pack('<I',r(RX)))
 st=wait(lambda:r(INT)&0xd000);assert st&0xd000==0x1000,f'Data completion error {st:#x}'
 w(INT,0x1000);assert r(STS)&3==0
 return bytes(out)
try:
 assert read(0x44000000)==0x523c3c3c
 assert r(CFG)&9==9 and r(STS)&3==0 and r(DMA)&1==0 and r(FIFO)&0x00ff00ff==0
 old_int,old_cfg,old_blk=r(INTEN),r(SDCFG),r(BLK)
 assert r(INT)&0xd700==0
 try:
  w(INTEN,0);w(SDCFG,old_cfg|0xff000000)
  out=pathlib.Path('build/msdc-pio');out.mkdir(exist_ok=True,parents=True)
  for lba in LBAS:
   a,b=sector(lba),sector(lba)
   (out/f'{lba:08x}.bin').write_bytes(a);(out/f'{lba:08x}-repeat.bin').write_bytes(b)
   print('PIO_SECTOR_RESULT',hex(lba),'DIFF',sum(u!=v for u,v in zip(a,b)),a[:8].hex(),hashlib.sha256(a).hexdigest(),flush=True)
   if lba==1:assert a[:8]==b'EFI PART'
 finally:
  # Restore controller settings only if no transfer is in progress.
  if r(STS)&3==0:
   w(BLK,old_blk);w(SDCFG,old_cfg);w(INTEN,old_int);print('CONTROLLER_SETTINGS_RESTORED',flush=True)
  else:print('CONTROLLER_BUSY_RECYCLE_REQUIRED',flush=True)
finally:usb.util.release_interface(x,0);usb.util.dispose_resources(x)
