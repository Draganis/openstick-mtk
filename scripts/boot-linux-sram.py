#!/usr/bin/env python3
"""Volatile single-core Linux boot; expects USB disconnect, does not write storage."""
import argparse,hashlib,pathlib,struct,usb.core,usb.util,time
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--launch',action='store_true',required=True);g=p.add_mutually_exclusive_group();g.add_argument('--trace-start-kernel',action='store_true');g.add_argument('--trace',choices=('rest_init','kernel_init','kernel_init_freeable','do_one_initcall','console_on_rootfs','deferred_probe_work_func','deferred_bus_probe','deferred_bus_return','deferred_first_flush_return','musb_before_child','musb_phy_power_return','musb_child_probe','musb_platform_init','musb_gadget_setup','musb_platform_return','musb_irq_before','musb_irq_return','musb_runtime_return','musb_runtime_before','musb_dma_missing','setup_arch','init_IRQ','time_init','console_init','run_init_process'));p.add_argument("--initcall-count",type=int,choices=(2,4,8,16,32,64,128,256,512,768,896,919,920,943));p.add_argument("--skip-deferred-probe",action="store_true",help="Diagnostic only: blacklist deferred_probe_initcall");p.add_argument("--deferred-count",type=int,choices=(2,3,4,5,6));p.add_argument("--deferred-stop-on-return",action="store_true");p.add_argument("--deferred-worker-exit",action="store_true",help="Also stop at deferred worker RET");p.add_argument("--deferred-post",choices=("lock","put"));p.add_argument("--pio-diagnostic",action="store_true",help="RAM-only PIO equivalent for exact original kernel; disables DMA before bypassing missing callbacks");p.add_argument("--pio-kernel",action="store_true",help="Boot the separately compiled PIO image, without original-image patches");args=p.parse_args()
assert not args.pio_kernel or (not args.trace and not args.trace_start_kernel and not args.pio_diagnostic and not args.deferred_count and not args.skip_deferred_probe and not args.initcall_count)
assert not args.pio_diagnostic or (not args.initcall_count and not args.deferred_count and not args.skip_deferred_probe)
assert not args.initcall_count or args.trace=="do_one_initcall"
assert not args.deferred_post or (args.deferred_count and not args.deferred_stop_on_return and not args.deferred_worker_exit)
assert not args.deferred_stop_on_return or args.deferred_count
assert not args.deferred_worker_exit or (args.deferred_count and not args.deferred_stop_on_return)
assert not args.deferred_count or (not args.trace and not args.trace_start_kernel and not args.initcall_count and not args.skip_deferred_probe)
trace_name='start_kernel' if args.trace_start_kernel else args.trace
trace_offsets={'start_kernel':0xfc0800,'rest_init':0x9b31ec,'kernel_init':0x9b32f0,'kernel_init_freeable':0xfc0fac,'do_one_initcall':0x240e4,'console_on_rootfs':0xfc0f40,'deferred_probe_work_func':0x5b9284,'deferred_bus_probe':0x5b9328,'deferred_bus_return':0x5b932c,'deferred_first_flush_return':0x5b96ac,'musb_before_child':0x6b6428,'musb_phy_power_return':0x6b6134,'musb_child_probe':0x6afcbc,'musb_platform_init':0x6b6028,'musb_gadget_setup':0x6b4bd4,'musb_platform_return':0x6afe6c,'musb_irq_before':0x6b03a0,'musb_irq_return':0x6b03a4,'musb_runtime_return':0x6b00b8,'musb_runtime_before':0x6b00b4,'musb_dma_missing':0x6aff64,'setup_arch':0xfc38a4,'init_IRQ':0xfc3230,'time_init':0xfc3e98,'console_init':0xfcefc0,'run_init_process':0x14360}
root=pathlib.Path('/home/lacha/opt/mtkclient');image=(root/'mtkclient/payloads/pl.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed'
assert 'Successfully loaded stage2' in (root/'recovery-ufi/plstage-ram-probe.log').read_text(errors='replace')

x=usb.core.find(idVendor=0xe8d,idProduct=0x2000);assert x and x.bus==1 and list(x.port_numbers)==[2,3,2]
ifs=[i for i in x.get_active_configuration() if {e.bEndpointAddress for e in i}>={1,0x81}];assert len(ifs)==1
iface=ifs[0].bInterfaceNumber
if x.is_kernel_driver_active(iface):x.detach_kernel_driver(iface)
usb.util.claim_interface(x,iface)
BASE=0x0021d800; SIZE=0x2500 if args.deferred_count else 0x2300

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
 out=pathlib.Path('build/linux-first-boot');(out/f'sram-original-{x.address}-{time.time_ns()}.bin').write_bytes(old)
 dt=(out/('board-skip-deferred.dtb' if args.skip_deferred_probe else 'board.dtb')).read_bytes();assert dt[:4]==bytes.fromhex('d00dfeed') and struct.unpack_from('>I',dt,4)[0]==len(dt) and len(dt)<=16384
 original_dt=read(0x4a200000,16384)
 assert original_dt[:14016]==pathlib.Path('build/sd-staging/BOARD.DTB').read_bytes()
 for name,a,n in (('PIO.BIN' if args.pio_kernel else 'KERNEL.BIN',0x48000000,19413000 if args.pio_kernel else 19415048),('INITRD.GZ',0x4a000000,1802142)):
  ref=(pathlib.Path('build/sd-staging')/name).read_bytes();assert len(ref)==n
  assert read(a,256)==ref[:256];off=(n-256)&~255;assert read(a+off,256)==ref[off:off+256]
 test=bytearray(old)
 for name,off,limit in (('el2-vectors',0,2048),('el3-vectors',0x800,2048),('start',0x1800,256),('el2',0x1c00,256),('el3-handler',0x1d00,256),('el3',0x1e00,1024),('el2-handler',0x2200,256)):
  path=out/'trace/handler.bin' if trace_name and name=='el3-handler' else out/(name+'.bin')
  if args.initcall_count and name in ('el3','el3-handler','el3-vectors'):path=out/'count'/{'el3':'count-el3.bin','el3-handler':'count-initcall.bin','el3-vectors':'count-vectors.bin'}[name]
  if args.deferred_count and name in ("el3","el3-vectors"):path=out/"count"/{"el3":"count-el3.bin","el3-vectors":"deferred-vectors.bin"}[name]
  if args.pio_kernel and name=="el2":path=out/"el2-pio.bin"
  code=path.read_bytes();assert 0<len(code)<=limit;test[off:off+len(code)]=code
 test[0x1b00:0x1c00]=bytes(256)
 if args.deferred_count:
  code=(out/"count/deferred-count.bin").read_bytes();assert len(code)<=512;test[0x2300:0x2300+len(code)]=code
  struct.pack_into("<I",test,0x1b00+136,args.deferred_count|(0x80000000 if args.deferred_stop_on_return else 0)|({"lock":0x40000000,"put":0x20000000}.get(args.deferred_post,0)))
 if args.initcall_count:struct.pack_into("<I",test,0x1b00+132,args.initcall_count)
 trace_original={}
 launched=False
 try:
  if trace_name or args.deferred_count or args.pio_diagnostic:
   ref=pathlib.Path('build/sd-staging/KERNEL.BIN').read_bytes()
   sites=[(trace_name,trace_offsets[trace_name])] if trace_name else ([('deferred_bus_probe',0x5b9328),('deferred_bus_return',0x5b932c)] if args.deferred_count else [])
   if args.deferred_post:sites.extend([('deferred_lock_return',0x5b9334),('deferred_put_return',0x5b933c)])
   if args.deferred_worker_exit:sites.append(('deferred_worker_exit',0x5b92d8))
   if trace_name or args.deferred_count:sites.append(('panic',0x15390))
   patches={}
   for name,offset in sites:
    page=offset&~255;pos=offset-page;addr=0x48000000+page
    if addr not in patches:
     original=read(addr,256);assert original==ref[page:page+256];trace_original[addr]=original;patches[addr]=bytearray(original)
    assert trace_original[addr][pos:pos+4]==bytes.fromhex({'deferred_bus_probe':'9afcff97','deferred_bus_return':'e00313aa','deferred_first_flush_return':'77760439','deferred_worker_exit':'c0035fd6','deferred_lock_return':'e00314aa','deferred_put_return':'deffff17','musb_before_child':'ce18fc97','musb_phy_power_return':'f303002a','musb_platform_return':'fc03002a','musb_irq_before':'6a12e897','musb_irq_return':'a00f0034','musb_runtime_return':'602342f9','musb_runtime_before':'1bfcff97','musb_dma_missing':'a14200d0'}.get(name,'3f2303d5'))
    patches[addr][pos:pos+4]=bytes.fromhex('63ea09d4')
    print('KERNEL_TRACE_SITE',name,hex(0x48000000+offset),flush=True)
   if args.pio_diagnostic:
    assert hashlib.sha256(ref).hexdigest()=='b880a34b542597a372eb029cf3e1c3b6247966d183902716c1c75a78633d4baf'
    for offset,before,after in ((0x1252718,'01','00'),(0x6aff58,'620000b4','1f2003d5'),(0x6aff60,'a10400b5','25000014')):
     page=offset&~255;pos=offset-page;addr=0x48000000+page
     if addr not in patches:
      original=read(addr,256);assert original==ref[page:page+256];trace_original[addr]=original;patches[addr]=bytearray(original)
     a=bytes.fromhex(before);z=bytes.fromhex(after);assert len(a)==len(z) and trace_original[addr][pos:pos+len(a)]==a
     patches[addr][pos:pos+len(z)]=z
     print('PIO_DIAGNOSTIC_PATCH',hex(0x48000000+offset),before,after,flush=True)
   for addr,patch in patches.items():
    write(addr,patch);assert read(addr,256)==patch;print('KERNEL_TRACE_PAGE_VERIFIED',hex(addr),flush=True)
  padded=dt+bytes(16384-len(dt));write(0x4a200000,padded);assert read(0x4a200000,16384)==padded
  print('HANDOFF_DTB_VERIFIED',len(dt),hashlib.sha256(dt).hexdigest(),flush=True)
  write(BASE,test);assert read(BASE,SIZE)==test;guard();print('LINUX_SRAM_HANDOFF_VERIFIED',flush=True)
  cmd(0x4001,BASE+0x1800);launched=True;print('LINUX_HANDOFF_REQUEST_SENT',flush=True)
  try:
   reply=recv(4,8000);print('UNEXPECTED_USB_REPLY',reply.hex(),flush=True)
  except usb.core.USBError as e:print('OLD_USB_SESSION_ENDED',str(e),flush=True)
 finally:
  if not launched:
   guard()
   for addr,original in trace_original.items():write(addr,original);assert read(addr,256)==original
   write(BASE,old);assert read(BASE,SIZE)==old;write(0x4a200000,original_dt);assert read(0x4a200000,16384)==original_dt
finally:usb.util.release_interface(x,iface);usb.util.dispose_resources(x)
