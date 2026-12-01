#!/usr/bin/env python3
"""Lab UFI MSDC1 SD protocol probe. Only volatile configuration and card reads."""
import hashlib,pathlib,struct,time,usb.core,usb.util
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000)
assert x and x.bus==1 and list(x.port_numbers)==[2,3,2]
assert {e.bEndpointAddress for e in x.get_active_configuration()[(0,0)]}=={1,0x81}
usb.util.claim_interface(x,0)
def send(b):assert x.write(1,b,timeout=1000)==len(b)
def recv(n):
 b=bytes(x.read(0x81,n,timeout=1000));assert len(b)==n;return b
def r(a):send(b'\x7a');send(struct.pack('>I',a));v=struct.unpack('>I',recv(4))[0];assert recv(1)==b'\x5a';return v
def w(a,v):
 assert a in {0x11240000+o for o in (0,12,16,48,52,56,80)}
 send(b'\x7b');send(struct.pack('>I',a));send(struct.pack('>I',v));assert recv(1)==b'\x5a'
base=0x11240000
CFG,INT,INTEN,FIFO,RX,SDCFG,CMD,ARG,STS,RESP,BLK,DMA=(0,12,16,20,28,48,52,56,60,64,80,156)
def rr(o):return r(base+o)
def ww(o,v):w(base+o,v)
def wait(f,sec=1):
 until=time.monotonic()+sec
 while time.monotonic()<until:
  v=f()
  if v:return v
 raise TimeoutError('poll timeout')
def cmd(n,arg=0,resp=1,data=False):
 assert n in (0,8,55,41,2,3,9,7,16,17)
 assert rr(STS)&3==0,'controller busy'
 ww(INT,0xd700)
 if data:ww(BLK,1)
 ww(ARG,arg);ww(CMD,n|(resp<<7)|(0x02000800 if data else 0))
 st=wait(lambda:rr(INT)&0x700);ww(INT,st);v=rr(RESP) if resp else 0
 print('SD_CMD',n,hex(arg),'INT',hex(st),'RESP',hex(v),flush=True)
 if st!=0x100:raise RuntimeError(f'CMD{n} error {st:#x}')
 return v
def sector(lba,sdhc):
 assert lba in (0,2048,2049,2054,2080,17312,32544)
 v=cmd(17,lba if sdhc else lba*512,data=True);assert not v&0xfdffa080
 b=bytearray()
 def ready():
  st=rr(INT);assert not st&0xc000,f'data error {st:#x}';return rr(FIFO)&255
 while len(b)<512:
  n=wait(ready,2);assert n%4==0 and n<=128
  for _ in range(min(n,512-len(b))//4):b.extend(struct.pack('<I',rr(RX)))
 st=wait(lambda:rr(INT)&0xd000,2);assert st==0x1000;ww(INT,st);return bytes(b)
try:
 assert r(0x44000000)==0x523c3c3c
 assert rr(CFG)&9==9 and rr(STS)&3==0 and rr(DMA)&1==0 and rr(FIFO)&0x00ff00ff==0
 # Verify the observed preloader pinmux for MSDC1 GPIO166..171.
 for pin in range(166,172):
  shift=(16 if pin%10>=5 else 0)+(pin%5)*3
  assert (r(0x10211300+(pin//10)*16)>>shift)&7==1
 cfg,ien,sdc,blk=rr(CFG),rr(INTEN),rr(SDCFG),rr(BLK)
 print('BEFORE',hex(cfg),hex(ien),hex(sdc),hex(blk),flush=True)
 try:
  ww(INTEN,0);ww(SDCFG,(sdc&~(0xff000000|0x30000|0x100000))|0xff000000)
  ww(CFG,(cfg&~0x3ff00)|0xff00|2)
  wait(lambda:rr(CFG)&0x80);time.sleep(.02)
  print('SLOW_CLOCK_CFG',hex(rr(CFG)),flush=True)
  cmd(0,0,0);v=cmd(8,0x1aa);assert v&0xfff==0x1aa,'not SD v2 response'
  for i in range(20):
   cmd(55);ocr=cmd(41,0x40ff8000,3)
   if ocr&0x80000000:break
   time.sleep(.05)
  else:raise TimeoutError('SD OCR busy')
  sdhc=bool(ocr&0x40000000);print('SD_READY',hex(ocr),'SDHC',sdhc,flush=True)
  cmd(2,0,2);cid=[rr(RESP+4*i) for i in range(4)];print('CID',*[hex(v) for v in cid],flush=True)
  rca=cmd(3)&0xffff0000;assert rca
  cmd(9,rca,2);csd=[rr(RESP+4*i) for i in range(4)];print('CSD',*[hex(v) for v in csd],flush=True)
  cmd(7,rca,7);wait(lambda:not rr(STS)&3)
  if not sdhc:cmd(16,512)
  out=pathlib.Path('build/msdc1-sd');out.mkdir(exist_ok=True,parents=True)
  for lba in (0,2048):
   a,b=sector(lba,sdhc),sector(lba,sdhc);assert a==b
   (out/f'lba-{lba}.bin').write_bytes(a);print('SD_SECTOR_OK',lba,hashlib.sha256(a).hexdigest(),a[:16].hex(),flush=True)
   assert a[510:]==b'\x55\xaa'
   if lba==0:print('MBR',a[446:462].hex(),flush=True);assert a[450]==0xc and struct.unpack_from('<I',a,454)[0]==2048
   else:print('FAT32_LABEL',repr(a[71:82]),'TYPE',repr(a[82:90]),flush=True);assert a[71:82]==b'OPENSTICK  '
  m=(out/'lba-0.bin').read_bytes();b=(out/'lba-2048.bin').read_bytes()
  size=(int.from_bytes(b''.join(struct.pack('>I',v) for v in reversed(csd)),'big')>>48)&0x3fffff
  capacity=(size+1)*1024
  start,count=struct.unpack_from('<II',m,454)
  bps,spc,res,nf=struct.unpack_from('<HBHB',b,11);total=struct.unpack_from('<I',b,32)[0];fs=struct.unpack_from('<I',b,36)[0];root=struct.unpack_from('<I',b,44)[0]
  assert (capacity,start,count,bps,spc,res,nf,total,fs,root)==(62333952,2048,62331904,512,32,32,2,62331904,15232,2)
  for lba in (2049,2054,2080,17312,32544):
   a,b=sector(lba,sdhc),sector(lba,sdhc);assert a==b; (out/f'lba-{lba}.bin').write_bytes(a);print('SD_METADATA_OK',lba,hashlib.sha256(a).hexdigest(),flush=True)
  assert (out/'lba-2080.bin').read_bytes()==(out/'lba-17312.bin').read_bytes()
  assert (out/'lba-2054.bin').read_bytes()==(out/'lba-2048.bin').read_bytes()
  root=(out/'lba-32544.bin').read_bytes();assert root[:11]==b'OPENSTICK  ' and root[11]==8
  print('FAT32_BOTH_FATS_BACKUP_BOOT_AND_ROOT_OK',flush=True)
  print('OPENSTICK_SD_IDENTIFIED',flush=True)
 finally:
  if rr(STS)&3==0:
   ww(BLK,blk);ww(SDCFG,sdc);ww(CFG,cfg);ww(INTEN,ien);print('HOST_CONFIG_RESTORED',flush=True)
  else:print('CONTROLLER_BUSY_RECYCLE_REQUIRED',flush=True)
finally:usb.util.release_interface(x,0);usb.util.dispose_resources(x)
