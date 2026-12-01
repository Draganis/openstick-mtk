#!/usr/bin/env python3
"""Read retained reset evidence through the known UFI's BROM CDC serial port."""
import argparse,pathlib,serial,struct
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--already-synced',action='store_true');p.add_argument('--mode',choices=('a32','a64','el2','dram'),default='a64');args=p.parse_args()
base=pathlib.Path('/sys/bus/usb/devices/1-2.3.2');assert (base/'idVendor').read_text().strip()=='0e8d' and (base/'idProduct').read_text().strip()=='0003'
ttys=[x for x in pathlib.Path('/sys/class/tty').glob('ttyACM*') if '1-2.3.2:' in str(x.resolve())];assert len(ttys)==1
with serial.Serial('/dev/'+ttys[0].name,115200,timeout=1,write_timeout=1,exclusive=True) as s:
 def exact(n):
  b=s.read(n);assert len(b)==n,(n,len(b));return b
 def echo(b):s.write(b);assert exact(len(b))==b
 if not args.already_synced:
  for v in (0xa0,0x0a,0x50,0x05):s.write(bytes([v]));assert exact(1)==bytes([v^255])
 print('BROM_SERIAL_READY',flush=True)
 def rd(a,n):
  echo(b'\xd1');echo(struct.pack('>I',a));echo(struct.pack('>I',n));assert struct.unpack('>H',exact(2))[0]<=255;v=exact(4*n);assert struct.unpack('>H',exact(2))[0]<=255;return b''.join(v[i:i+4][::-1] for i in range(0,len(v),4))
 files={'dram':[(0x21f000,'el2-start-a32'),(0x21f100,'el2-handoff-a64'),(0x21f400,'el2-dram-a64')],'a32':[(0x21f000,'warm-reset-a32-only'),(0x21f200,'warm-reset-resume-a32')],'a64':[(0x21f000,'warm-reset-roundtrip-a32'),(0x21f100,'warm-reset-roundtrip-a64'),(0x21f200,'warm-reset-resume-a32')],'el2':[(0x21f000,'el2-start-a32'),(0x21f100,'el2-handoff-a64'),(0x21f400,'el2-lower-a64')]}[args.mode]
 for a,name in files:
  b=rd(a,64);assert rd(a,64)==b;print(name,'RETAINED',b.startswith(pathlib.Path('build/sram-probe',name+'.bin').read_bytes()),flush=True)
 b=rd(0x21f300,64);assert rd(0x21f300,64)==b
 print('A64_MARKER',hex(struct.unpack_from('<I',b,56)[0]),'EL',hex(struct.unpack_from('<I',b,60)[0]),'A32_RESUME_MARKER',hex(struct.unpack_from('<I',b,72)[0]),flush=True)
 if args.mode in ('el2','dram'):print('ESR_EL3',hex(struct.unpack_from('<Q',b,96)[0]),'ELR_EL3',hex(struct.unpack_from('<Q',b,104)[0]),flush=True)
 if args.mode in ('el2','dram'):print('EL2_MARKER',hex(struct.unpack_from('<I',b,80)[0]),'EL2_CURRENTEL',hex(struct.unpack_from('<I',b,84)[0]),'EL3_RETURN_MARKER',hex(struct.unpack_from('<I',b,88)[0]),flush=True)
 if args.mode=='dram':print('EL2_DRAM_MATCH_WORDS',*struct.unpack_from('<3I',b,112),flush=True)
 for name,a in [('VECTOR',0x10200038),('WDT_STATUS',0x1021200c)]:
  b=rd(a,1);assert rd(a,1)==b;print(name,hex(struct.unpack('<I',b)[0]),flush=True)
