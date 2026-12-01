#!/usr/bin/env python3
"""Compare immediate and delayed volatile RAM readback; no jump or flash access."""
import argparse, hashlib, struct, usb.core, usb.util
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--size", type=int, choices=(65536,262144), default=65536)
args=parser.parse_args()
x=usb.core.find(idVendor=0xe8d,idProduct=3)
assert x is not None and x.bus==1 and list(x.port_numbers)==[2,3,2]
if x.is_kernel_driver_active(1): x.detach_kernel_driver(1)
usb.util.claim_interface(x,1)
BASE=0x44000000
SIZE=args.size
CHUNK=256

def command(*words):
    for w in (0xf00dd00d,*words):
        assert x.write(1,struct.pack('>I',w),timeout=1000)==4

def recv(n):
    b=bytearray()
    while len(b)<n:
        part=x.read(0x81,min(64,n-len(b)),timeout=1500)
        assert len(part)
        b.extend(part)
    return bytes(b)

def read(a,n):
    b=bytearray()
    for off in range(0,n,CHUNK):
        command(0x4002,a+off,CHUNK); b.extend(recv(CHUNK))
    return bytes(b)

def write(a,b):
    for off in range(0,len(b),CHUNK):
        part=b[off:off+CHUNK]
        command(0x4000,a+off,len(part))
        assert x.write(1,part,timeout=2000)==len(part)
        assert recv(4)==bytes.fromhex('d0d0d0d0')

try:
    original=read(BASE,SIZE)
    assert read(BASE,SIZE)==original,'Unstable initial read'
    print('BASELINE_SHA256',hashlib.sha256(original).hexdigest(),flush=True)
    pattern=hashlib.shake_256(b'OpenStick volatile RAM test v1').digest(SIZE)
    try:
        immediate_bad=[]
        for off in range(0,SIZE,CHUNK):
            part=pattern[off:off+CHUNK]
            write(BASE+off,part)
            if read(BASE+off,CHUNK)!=part: immediate_bad.append(off//CHUNK)
        print('IMMEDIATE_BAD',len(immediate_bad),immediate_bad[:16],flush=True)
        actual=read(BASE,SIZE)
        print('DELAYED_ZERO_BLOCKS',sum(not any(actual[i:i+CHUNK]) for i in range(0,SIZE,CHUNK)),flush=True)
        if actual != pattern:
            bad=[i for i,(a,b) in enumerate(zip(actual,pattern)) if a!=b]
            blocks=[off//CHUNK for off in range(0,SIZE,CHUNK) if actual[off:off+CHUNK]!=pattern[off:off+CHUNK]]
            lookup={pattern[off:off+CHUNK]:off//CHUNK for off in range(0,SIZE,CHUNK)}
            print('MISMATCH_BYTES',len(bad),'FIRST_OFFSETS', [hex(i) for i in bad[:16]],flush=True)
            print('MISMATCH_BLOCKS',len(blocks),'FIRST_BLOCK_MAPPINGS',[(i,lookup.get(actual[i*CHUNK:(i+1)*CHUNK])) for i in blocks[:32]],flush=True)
            print('ACTUAL_UNIQUE_BLOCKS',len({actual[i:i+CHUNK] for i in range(0,SIZE,CHUNK)}),flush=True)
            # Compare the same addresses using smaller read requests.
            for i in blocks[:8]:
                addr=BASE+i*CHUNK
                expected=pattern[i*CHUNK:(i+1)*CHUNK]
                results=[]
                for width in (256,64,4):
                    buf=bytearray()
                    for pos in range(0,CHUNK,width):
                        command(0x4002,addr+pos,width)
                        buf.extend(recv(width))
                    results.append((width,buf==expected,not any(buf)))
                print('READ_WIDTH_COMPARISON',hex(addr),results,flush=True)
            raise AssertionError('Bulk write verification mismatch')
        print(f'BULK_RAM_{SIZE}_OK',hashlib.sha256(actual).hexdigest(),flush=True)
    finally:
        write(BASE,original)
        assert read(BASE,SIZE)==original,'Bulk restore verification mismatch'
        print('BULK_ORIGINAL_RESTORED',flush=True)
finally:
    usb.util.release_interface(x,1)
    usb.util.dispose_resources(x)
