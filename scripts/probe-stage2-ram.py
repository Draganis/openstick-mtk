#!/usr/bin/env python3
"""Bounded volatile RAM probe on the known lab UFI, never accesses flash."""
import hashlib
import struct
import usb.core
import usb.util

x = usb.core.find(idVendor=0xe8d, idProduct=3)
assert x is not None and x.bus == 1 and list(x.port_numbers) == [2,3,2], 'Unexpected USB target'
if x.is_kernel_driver_active(1):
    x.detach_kernel_driver(1)
usb.util.claim_interface(x, 1)

def command(*words):
    for w in (0xf00dd00d, *words):
        assert x.write(1, struct.pack('>I', w), timeout=1000) == 4

def receive(n):
    b = bytearray()
    while len(b) < n:
        part = x.read(0x81, min(64,n-len(b)), timeout=1500)
        assert len(part), 'Empty USB read'
        b.extend(part)
    return bytes(b)

def read(a, n=256):
    command(0x4002, a, n)
    return receive(n)

def write(a, b):
    assert len(b) == 256
    command(0x4000, a, len(b))
    assert x.write(1,b,timeout=2000) == len(b)
    assert receive(4) == bytes.fromhex('d0d0d0d0'), 'Invalid RAM write ACK'

# Candidate initramfs area only. Actual DRAM mapping remains unverified.
a, b = 0x44000000, 0x44001000
try:
    code = read(0x201000)
    assert code == read(0x201000) and any(code), 'Stage2 SRAM not stable'
    original_a, original_b = read(a), read(b)
    assert original_a == read(a) and original_b == read(b), 'Baseline not stable'
    pattern = bytes((i*73+19)%256 for i in range(256))
    inverse = bytes(v^255 for v in pattern)
    try:
        write(a, pattern)
        assert read(a) == pattern, 'First pattern mismatch'
        assert read(b) == original_b, 'Candidate addresses alias'
        write(b, inverse)
        assert read(b) == inverse and read(a) == pattern, 'Second pattern mismatch or alias'
        assert read(0x201000) == code, 'Stage2 SRAM changed'
        print('DRAM_TWO_ADDRESS_PATTERNS_OK', flush=True)
    finally:
        write(b, original_b)
        write(a, original_a)
        assert read(a) == original_a and read(b) == original_b, 'Restore mismatch'
        print('DRAM_ORIGINAL_BYTES_RESTORED', flush=True)
finally:
    usb.util.release_interface(x,1)
    usb.util.dispose_resources(x)
