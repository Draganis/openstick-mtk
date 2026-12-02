#!/usr/bin/env python3
"""Read retained boot evidence from the exact lab UFI's BROM CDC serial port."""
import argparse,pathlib,serial,struct
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--already-synced',action='store_true');g=p.add_mutually_exclusive_group();g.add_argument('--expect-start-kernel',action='store_true');g.add_argument('--expect-trace',choices=('rest_init','kernel_init','kernel_init_freeable','do_one_initcall','console_on_rootfs','deferred_probe_work_func','deferred_bus_probe','deferred_bus_return','deferred_first_flush_return','musb_before_child','musb_phy_power_return','musb_child_probe','musb_platform_init','musb_gadget_setup','musb_platform_return','musb_irq_before','musb_irq_return','musb_runtime_return','musb_runtime_before','musb_dma_missing','setup_arch','init_IRQ','time_init','console_init','run_init_process','panic'));p.add_argument("--expect-initcall-count",type=int);p.add_argument("--expect-deferred-count",type=int,choices=(2,3,4,5,6));p.add_argument("--expect-deferred-return",action="store_true");p.add_argument("--expect-worker-exit",action="store_true");p.add_argument("--expect-deferred-post",choices=("lock","put"));args=p.parse_args()
base=pathlib.Path('/sys/bus/usb/devices/1-2.3.2');assert (base/'idVendor').read_text().strip()=='0e8d' and (base/'idProduct').read_text().strip()=='0003'
ttys=[x for x in pathlib.Path('/sys/class/tty').glob('ttyACM*') if '1-2.3.2:' in str(x.resolve())];assert len(ttys)==1
with serial.Serial('/dev/'+ttys[0].name,115200,timeout=1,write_timeout=1,exclusive=True) as s:
 def exact(n):
  b=s.read(n);assert len(b)==n,(n,len(b));return b
 def echo(b):s.write(b);assert exact(len(b))==b
 if not args.already_synced:
  for v in (0xa0,0x0a,0x50,0x05):s.write(bytes([v]));assert exact(1)==bytes([v^255])
 print('BROM_SERIAL_READY')
 def rd(a,n):
  echo(b'\xd1');echo(struct.pack('>I',a));echo(struct.pack('>I',n));assert struct.unpack('>H',exact(2))[0]<=255;v=exact(4*n);assert struct.unpack('>H',exact(2))[0]<=255;return b''.join(v[i:i+4][::-1] for i in range(0,len(v),4))
 b=rd(0x21f300,64);assert rd(0x21f300,64)==b
 for name,off in [('A32',0),('EL3',4),('A64_MARK',8),('SETUP_STAGE',12),('EL2',16),('EL2_MARK',20),('LINUX_ENTRY',24),('EL3_EXCEPTION',28),('EL2_EXCEPTION',56)]:print(name,hex(struct.unpack_from('<I',b,off)[0]))
 for name,off in [('ESR_EL3',32),('ELR_EL3',40),('X0_EL3',48),('ESR_EL2',64),('ELR_EL2',72),('FAR_EL2',80)]:print(name,hex(struct.unpack_from('<Q',b,off)[0]))
 if args.expect_trace:
  offsets={'rest_init':0x9b31ec,'kernel_init':0x9b32f0,'kernel_init_freeable':0xfc0fac,'do_one_initcall':0x240e4,'console_on_rootfs':0xfc0f40,'deferred_probe_work_func':0x5b9284,'deferred_bus_probe':0x5b9328,'deferred_bus_return':0x5b932c,'deferred_first_flush_return':0x5b96ac,'musb_before_child':0x6b6428,'musb_phy_power_return':0x6b6134,'musb_child_probe':0x6afcbc,'musb_platform_init':0x6b6028,'musb_gadget_setup':0x6b4bd4,'musb_platform_return':0x6afe6c,'musb_irq_before':0x6b03a0,'musb_irq_return':0x6b03a4,'musb_runtime_return':0x6b00b8,'musb_runtime_before':0x6b00b4,'musb_dma_missing':0x6aff64,'setup_arch':0xfc38a4,'init_IRQ':0xfc3230,'time_init':0xfc3e98,'console_init':0xfcefc0,'run_init_process':0x14360,'panic':0x15390}
  assert struct.unpack_from('<8I',b)==(0x41333242,12,0x41363442,3,8,0x454c3242,0x4c4e5821,0x454c3346)
  assert struct.unpack_from('<QQ',b,32)==(0x5e004f53,0xffff800080000000+offsets[args.expect_trace]+4)
  print('LINUX_TRACE_CONFIRMED',args.expect_trace)
 if args.expect_start_kernel:
  assert struct.unpack_from('<8I',b)==(0x41333242,12,0x41363442,3,8,0x454c3242,0x4c4e5821,0x454c3346)
  assert struct.unpack_from('<QQ',b,32)==(0x5e004f53,0xffff800080fc0804)
  print('LINUX_START_KERNEL_CONFIRMED')

 if args.expect_initcall_count is not None:
  assert struct.unpack_from('<QQ',b,32)==(0x5e004f53,0xffff8000800240e8)
  counter=rd(0x21f380,4);assert rd(0x21f380,4)==counter
  n,target,fn=struct.unpack('<IIQ',counter);assert n==target==args.expect_initcall_count
  assert fn==struct.unpack_from('<Q',b,48)[0]
  symbols=[line.strip() for line in pathlib.Path('build/mt6735-diagnostic/System.map').read_text().splitlines() if line.startswith(f'{fn:016x} ')]
  print('INITCALL_COUNT',n,'TARGET',target,'FUNCTION',hex(fn),symbols)

 if args.expect_deferred_count is not None:
  assert struct.unpack_from('<QQ',b,32)==(0x5e004f53,{"lock":0xffff8000805b9338,"put":0xffff8000805b9340}.get(args.expect_deferred_post,0xffff8000805b92dc if args.expect_worker_exit else (0xffff8000805b9330 if args.expect_deferred_return else 0xffff8000805b932c)))
  c=rd(0x21f380,32);assert rd(0x21f380,32)==c
  entered,returned,target=struct.unpack_from('<III',c);assert (target&0xffff)==args.expect_deferred_count
  if args.expect_worker_exit:assert 0<=entered==returned<target
  elif args.expect_deferred_post:
   assert entered==returned==args.expect_deferred_count
   locks=struct.unpack_from("<I",c,12)[0];puts=struct.unpack_from("<I",b,124)[0]
   assert locks==entered and puts==entered-(1 if args.expect_deferred_post=="lock" else 0)
   print("DEFERRED_POST_COUNTS",locks,puts)
  else:assert entered==(target&0x7fffffff) and returned==entered-(0 if args.expect_deferred_return else 1)
  assert bool(target&0x80000000)==args.expect_deferred_return
  entries=struct.unpack_from('<6Q',c,32);returns=struct.unpack_from('<6Q',c,80)
  assert entries[:returned]==returns[:returned]
  if not args.expect_deferred_return and not args.expect_worker_exit and not args.expect_deferred_post:assert entries[entered-1]==struct.unpack_from('<Q',b,48)[0]
  print('DEFERRED_PROBE_COUNTS',entered,returned,target)
  for i in range(entered):print('DEFERRED_DEVICE_POINTER',i+1,hex(entries[i]),'returned',i<returned)
