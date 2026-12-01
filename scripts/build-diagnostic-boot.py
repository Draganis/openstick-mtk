#!/usr/bin/env python3
"""Build and validate an OFFLINE experimental Android legacy boot candidate.
Not a verified LK-compatible or flash-ready image. Never accesses a device.
"""
import gzip
import hashlib
import json
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build'
OUT = BUILD / 'boot-candidate'
PAGE = 2048
LIMIT = 16 * 1024 * 1024
RAM_START, RAM_END = 0x40000000, 0x50000000  # inferred only
KADDR, RADDR, TAGS = 0x40000000, 0x44000000, 0x4e000000
CMD = b'bootopt=64S3,32N2,64N2 console=ttyS0,115200 rdinit=/init maxcpus=1 nokaslr'

def aligned(data):
    return data + bytes((-len(data)) % PAGE)

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

raw = (BUILD / 'mt6735-diagnostic/arch/arm64/boot/Image').read_bytes()
compressed = (BUILD / 'mt6735-diagnostic/arch/arm64/boot/Image.gz').read_bytes()
dtb = (BUILD / 'board-dt/ufi6735w-v1.1-diagnostic.dtb').read_bytes()
ramdisk = (BUILD / 'usb-initramfs.cpio.gz').read_bytes()
require(raw[56:60] == b'ARMd', 'ARM64 header magic')
offset, image_size, flags = struct.unpack_from('<QQQ', raw, 8)
require(image_size >= len(raw), 'unexpected ARM64 effective image size')
require((KADDR - offset) % 0x200000 == 0, 'ARM64 kernel placement alignment')
require(gzip.decompress(compressed) == raw, 'compressed kernel mismatch')
require(struct.unpack_from('>II', dtb) == (0xd00dfeed, len(dtb)), 'FDT header mismatch')
require(gzip.decompress(ramdisk).startswith(b'070701'), 'not a newc initramfs')
regions = [('kernel', KADDR, KADDR + image_size), ('ramdisk', RADDR, RADDR + len(ramdisk)), ('DTB candidate', TAGS, TAGS + len(dtb)), ('known SoC ATF reservation', 0x43000000, 0x43030000)]
for i, (name, start, end) in enumerate(regions):
    require(RAM_START <= start < end <= RAM_END, f'{name} outside candidate RAM')
    for other, a, b in regions[:i]:
        require(end <= a or b <= start, f'{name} overlaps {other}')
# LK-style appended DTB candidate; exact device LK handling still unknown.
kernel = compressed + dtb
fields = (len(kernel), KADDR, len(ramdisk), RADDR, 0, 0x40f00000, TAGS, PAGE, 0, 0)
h = hashlib.sha1()
for payload in (kernel, ramdisk, b''):
    h.update(payload)
    h.update(struct.pack('<I', len(payload)))
header = struct.pack('<8s10I16s512s32s1024s', b'ANDROID!', *fields, b'openstick-mtk', CMD, h.digest(), b'')
image = aligned(header) + aligned(kernel) + aligned(ramdisk)
require(len(image) <= LIMIT, 'candidate exceeds boot partition')
# Parse the serialized layout independently and compare both payloads.
magic, *parsed = struct.unpack_from('<8s10I', image)
require(magic == b'ANDROID!' and tuple(parsed) == fields, 'header round trip')
koff = parsed[7]
roff = koff + ((parsed[0]+PAGE-1)//PAGE)*PAGE
k = image[koff:koff+parsed[0]]
r = image[roff:roff+parsed[2]]
dec = zlib.decompressobj(31)
require(dec.decompress(k) == raw and dec.eof and dec.unused_data == dtb, 'kernel/DTB round trip')
require(r == ramdisk, 'ramdisk round trip')
OUT.mkdir(parents=True, exist_ok=True)
path = OUT / 'boot-experimental-not-flash-ready.img'
path.write_bytes(image)
manifest = {'status':'offline candidate only; not flash ready', 'size_bytes':len(image), 'sha256':sha(image), 'partition_limit_bytes':LIMIT, 'header_page_size':PAGE, 'kernel_payload_bytes':len(kernel), 'kernel_raw_bytes':len(raw), 'kernel_effective_bytes':image_size, 'kernel_text_offset':hex(offset), 'kernel_flags':hex(flags), 'ramdisk_bytes':len(ramdisk), 'dtb_bytes':len(dtb), 'cmdline':CMD.decode(), 'regions':[{ 'name':n,'start':hex(a),'end_exclusive':hex(b)} for n,a,b in regions], 'unknowns':['LK ARM64 switch','LK gzip support and appended DTB handling','actual board RAM map and firmware reservations','eMMC reliability','actual board boot']}
(OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
print(json.dumps(manifest, indent=2))
