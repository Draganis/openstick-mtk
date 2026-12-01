#!/usr/bin/env python3
# Read-only flash probe; run only after verified Stage2 launch on swimputer.
import usb.core, usb.util, struct, time
x=usb.core.find(idVendor=0xe8d,idProduct=3)
assert x is not None and x.bus == 1 and list(x.port_numbers)==[2,3,2], 'Unexpected USB target'
if x.is_kernel_driver_active(1): x.detach_kernel_driver(1)
usb.util.claim_interface(x,1)
def cmd(*words):
    print('TX',*[hex(w) for w in words],flush=True)
    for w in (0xf00dd00d,*words):
        assert x.write(1,struct.pack('>I',w),timeout=1000)==4
def read(n):
    b=bytearray()
    while len(b)<n:
        try: b.extend(x.read(0x81,min(64,n-len(b)),timeout=1500))
        except usb.core.USBTimeoutError: break
    print('RX',len(b),b[:16].hex(),flush=True)
    return bytes(b)
try:
    cmd(0x6001); status=read(4)
    if status==bytes(4):
        cmd(0x6000); time.sleep(2); assert read(4)==bytes.fromhex('d1d1d1d1')
        cmd(0x6001); status=read(4)
    assert status==bytes.fromhex('00000001')
    cmd(0x1002,0); cmd(0x1000,1,1); b=read(512)
    print('GPT magic',b.startswith(b'EFI PART'),'nonzero',sum(v!=0 for v in b))
    if len(b)!=512 or not b.startswith(b'EFI PART'): raise SystemExit(1)
finally:
    usb.util.release_interface(x,1); usb.util.dispose_resources(x)
