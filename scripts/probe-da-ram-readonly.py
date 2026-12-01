#!/usr/bin/env python3
"""Read-only register-protocol comparison after legacy DA startup on lab UFI."""
import hashlib, struct, usb.core, usb.util
x=usb.core.find(idVendor=0xe8d,idProduct=0x2000)
assert x is not None and x.bus==1 and list(x.port_numbers)==[2,3,2], 'Unexpected target'
iface=x.get_active_configuration()[(0,0)]
assert {ep.bEndpointAddress for ep in iface}=={1,0x81}, 'Unexpected endpoints'
if x.is_kernel_driver_active(0): x.detach_kernel_driver(0)
usb.util.claim_interface(x,0)
def send(data):
    assert x.write(1,data,timeout=1000)==len(data)
def readword(a):
    send(b'\x7a'); send(struct.pack('>I',a))
    b=bytes(x.read(0x81,4,timeout=1000))
    assert len(b)==4
    assert bytes(x.read(0x81,1,timeout=1000))==b'\x5a'
    return b[::-1]
def read(a):
    return b''.join(readword(a+i) for i in range(0,256,4))
try:
    for a in (0x40000000,0x44000000,0x44001000,0x46000000,0x46010000,0x46011000,0x48000000):
        samples=[read(a) for _ in range(3)]
        print(hex(a),'stable',samples[0]==samples[1]==samples[2], 'different_bytes', [sum(u!=v for u,v in zip(samples[0],s)) for s in samples[1:]], 'head',samples[0][:16].hex(),flush=True)
finally:
    usb.util.release_interface(x,0); usb.util.dispose_resources(x)
