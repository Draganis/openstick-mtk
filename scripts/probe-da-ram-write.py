#!/usr/bin/env python3
"""Small reversible RAM probe via the initialized legacy DA. No flash commands."""
import struct, time, usb.core, usb.util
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
    return struct.unpack('>I',b)[0]
def write(a,v):
    send(b'\x7b'); send(struct.pack('>I',a)); send(struct.pack('>I',v))
    assert bytes(x.read(0x81,1,timeout=1000))==b'\x5a'
# Avoid DA code at 0x40000000 and repeated test marker addresses.
a=0x46011000
watch=(a, a+4, 0x44011000, 0x48011000, 0x46001000)
try:
    old={p:word(p) for p in watch}
    assert old=={p:word(p) for p in watch},'Baseline changed'
    for mask in (0x13579bdf,0xeca86420):
        value=old[a]^mask
        try:
            write(a,value)
            immediate=word(a)
            time.sleep(0.25)
            delayed=word(a)
            others={p:word(p) for p in watch if p!=a}
            print('PATTERN',hex(mask),'immediate',immediate==value,'delayed',delayed==value,'other_addresses_unchanged',all(v==old[p] for p,v in others.items()),flush=True)
            assert immediate==delayed==value,'DA RAM write mismatch'
            assert all(v==old[p] for p,v in others.items()),'Possible address alias'
        finally:
            write(a,old[a]); assert word(a)==old[a],'Restore mismatch'
            assert old=={p:word(p) for p in watch},'Baseline restore mismatch'
            print('DA_RAM_WORD_RESTORED',flush=True)
    print('DA_RAM_WORD_OK',flush=True)
finally:
    usb.util.release_interface(x,0); usb.util.dispose_resources(x)
