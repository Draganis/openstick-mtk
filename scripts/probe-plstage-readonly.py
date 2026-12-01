#!/usr/bin/env python3
"""Read-only smoke test after upstream plstage launch; no writes or jumps."""
import hashlib, pathlib, struct, usb.core, usb.util
root=pathlib.Path('/home/lacha/opt/mtkclient')
log=root/'recovery-ufi/plstage-ram-probe.log'
assert 'Successfully loaded stage2' in log.read_text(errors='replace'), 'No confirmed plstage launch'
image=(root/'mtkclient/payloads/pl.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed'
# Locate exactly the lab device and its bulk endpoint pair.
devices=[d for d in usb.core.find(find_all=True,idVendor=0xe8d) if d.bus==1 and list(d.port_numbers)==[2,3,2]]
assert len(devices)==1
x=devices[0]; assert x.idProduct in (0x2000,0x0003)
interfaces=[i for i in x.get_active_configuration() if {e.bEndpointAddress for e in i} >= {1,0x81}]
assert len(interfaces)==1
iface=interfaces[0].bInterfaceNumber
if x.is_kernel_driver_active(iface): x.detach_kernel_driver(iface)
usb.util.claim_interface(x,iface)
def read(a,n=256):
    for w in (0xf00dd00d,0x4002,a,n):
        assert x.write(1,struct.pack('>I',w),timeout=1000)==4
    b=bytearray()
    while len(b)<n:
        part=x.read(0x81,n-len(b),timeout=1500)
        assert len(part)
        b.extend(part)
    return bytes(b)
try:
    code=read(0x40200000)
    assert code==image[:256] and read(0x40200000)==code,'Payload readback mismatch'
    print('PLSTAGE_CODE_READBACK_OK',flush=True)
    for a in (0x44000000,0x46011000):
        v=read(a); assert read(a)==v,'Unstable read'
        print('PLSTAGE_READ_STABLE',hex(a),hashlib.sha256(v).hexdigest(),flush=True)
finally:
    usb.util.release_interface(x,iface); usb.util.dispose_resources(x)
