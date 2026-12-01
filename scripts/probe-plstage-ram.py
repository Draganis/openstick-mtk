#!/usr/bin/env python3
"""Reversible bounded RAM transfer after verified resident-preloader payload launch."""
import argparse, hashlib, pathlib, struct, time, usb.core, usb.util
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--size',type=int,choices=(4096,32768,65536,262144),default=4096)
p.add_argument('--offset',type=lambda x:int(x,0),default=0)
args=p.parse_args()
assert args.offset in range(0,1048576,65536) and args.offset+args.size<=1048576, 'Outside bounded scratch range' 
root=pathlib.Path('/home/lacha/opt/mtkclient')
image=(root/'mtkclient/payloads/pl.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed'
assert 'Successfully loaded stage2' in (root/'recovery-ufi/plstage-ram-probe.log').read_text(errors='replace')
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000)
assert x is not None and x.bus==1 and list(x.port_numbers)==[2,3,2]
ifs=[i for i in x.get_active_configuration() if {e.bEndpointAddress for e in i}>={1,0x81}]
assert len(ifs)==1
iface=ifs[0].bInterfaceNumber
if x.is_kernel_driver_active(iface): x.detach_kernel_driver(iface)
usb.util.claim_interface(x,iface)
BASE=0x46011000+args.offset; SIZE=args.size; CHUNK=256

def command(*words):
    for w in (0xf00dd00d,*words): assert x.write(1,struct.pack('>I',w),timeout=1000)==4

def recv(n):
    b=bytearray()
    while len(b)<n:
        part=x.read(0x81,n-len(b),timeout=1500)
        assert len(part)
        b.extend(part)
    return bytes(b)

def read(a,n):
    out=bytearray()
    for off in range(0,n,CHUNK):
        width=min(n-off,CHUNK); command(0x4002,a+off,width); out.extend(recv(width))
    return bytes(out)

def write(a,b):
    for off in range(0,len(b),CHUNK):
        block=b[off:off+CHUNK]; command(0x4000,a+off,len(block))
        assert x.write(1,block,timeout=2000)==len(block)
        assert recv(4)==bytes.fromhex('d0d0d0d0'),'Invalid write ACK'

try:
    assert read(0x40200000,256)==image[:256],'Resident code not verified'
    original=read(BASE,SIZE)
    assert read(BASE,SIZE)==original,'Unstable baseline'
    watch={a:read(a,64) for a in (0x44011000,0x48011000,BASE-64,BASE+SIZE)}
    backup=pathlib.Path('build')/f'plstage-ram-original-{BASE:08x}-{SIZE}.bin'
    backup.write_bytes(original)
    print('BASELINE_STABLE',hex(BASE),hashlib.sha256(original).hexdigest(),flush=True)
    pattern=hashlib.shake_256(b'OpenStick DA RAM probe v1'+struct.pack('<I',BASE)).digest(SIZE)
    try:
        write(BASE,pattern)
        immediate=read(BASE,SIZE)
        time.sleep(0.5)
        delayed=read(BASE,SIZE)
        print('IMMEDIATE_DIFFERING_BYTES',sum(a!=b for a,b in zip(immediate,pattern)),flush=True)
        print('DELAYED_DIFFERING_BYTES',sum(a!=b for a,b in zip(delayed,pattern)),flush=True)
        assert immediate==delayed==pattern,'Block integrity failure'
        assert all(read(a,64)==v for a,v in watch.items()),'Watch range changed'
        print(f'PLSTAGE_RAM_{SIZE}_OK',hashlib.sha256(delayed).hexdigest(),flush=True)
    finally:
        write(BASE,original)
        assert read(BASE,SIZE)==original,'Restore mismatch'
        assert all(read(a,64)==v for a,v in watch.items()),'Watch range changed after restore'
        assert read(0x40200000,256)==image[:256],'Resident code changed'
        print('PLSTAGE_RAM_BLOCK_RESTORED',flush=True)
finally:
    usb.util.release_interface(x,iface); usb.util.dispose_resources(x)
