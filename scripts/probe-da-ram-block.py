#!/usr/bin/env python3
"""Reversible 4, 32 or 256 KiB RAM integrity test through legacy DA word access."""
import argparse, hashlib, struct, time, usb.core, usb.util
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--size", type=int, choices=(4096,32768,262144), default=4096)
args=parser.parse_args()
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000)
assert x is not None and x.bus==1 and list(x.port_numbers)==[2,3,2]
assert {ep.bEndpointAddress for ep in x.get_active_configuration()[(0,0)]}=={1,0x81}
if x.is_kernel_driver_active(0): x.detach_kernel_driver(0)
usb.util.claim_interface(x,0)
def send(data):
    assert x.write(1,data,timeout=1000)==len(data)
def word(a):
    send(b'\x7a'); send(struct.pack('>I',a))
    b=bytes(x.read(0x81,4,timeout=1000)); assert len(b)==4
    assert bytes(x.read(0x81,1,timeout=1000))==b'\x5a'
    return b[::-1]
def read(a,n):
    out=bytearray()
    for i in range(0,n,4):
        out.extend(word(a+i))
        if n>=262144 and (i+4)%65536==0: print('READ',hex(a),i+4,n,flush=True)
    return bytes(out)
def write(a,b):
    for i in range(0,len(b),4):
        send(b'\x7b'); send(struct.pack('>I',a+i)); send(b[i:i+4][::-1])
        assert bytes(x.read(0x81,1,timeout=1000))==b'\x5a'
        if len(b)>=262144 and (i+4)%65536==0: print('WRITE',hex(a),i+4,len(b),flush=True)
BASE=0x46011000; SIZE=args.size
try:
    original=read(BASE,SIZE)
    assert read(BASE,SIZE)==original,'Unstable baseline'
    print('BASELINE_STABLE',hashlib.sha256(original).hexdigest(),flush=True)
    watch={a:read(a,64) for a in (0x44011000,0x48011000,BASE-64,BASE+SIZE)}
    pattern=hashlib.shake_256(b'OpenStick DA RAM probe v1').digest(SIZE)
    try:
        write(BASE,pattern)
        immediate=read(BASE,SIZE)
        time.sleep(0.5)
        delayed=read(BASE,SIZE)
        print('IMMEDIATE_DIFFERING_BYTES',sum(a!=b for a,b in zip(immediate,pattern)),flush=True)
        print('DELAYED_DIFFERING_BYTES',sum(a!=b for a,b in zip(delayed,pattern)),flush=True)
        assert immediate==delayed==pattern,'Block integrity failure'
        assert all(read(a,64)==v for a,v in watch.items()),'Watch range changed'
        print(f'DA_RAM_{SIZE}_OK',hashlib.sha256(delayed).hexdigest(),flush=True)
    finally:
        write(BASE,original)
        assert read(BASE,SIZE)==original,'Restore mismatch'
        assert all(read(a,64)==v for a,v in watch.items()),'Watch range changed after restore'
        print('DA_RAM_BLOCK_RESTORED',flush=True)
finally:
    usb.util.release_interface(x,0); usb.util.dispose_resources(x)
