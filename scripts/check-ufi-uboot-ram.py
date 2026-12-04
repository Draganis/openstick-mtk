#!/usr/bin/env python3
"""Offline RAM budget only; no device access or loading."""
from pathlib import Path
import re
import struct
import subprocess

root = Path(__file__).resolve().parents[1]
out = root / 'build/u-boot-ufi'
stage = root / 'build/sd-staging'
source = root / 'sources/u-boot-ufi-local'
MiB = 1 << 20

def read(*args):
    return subprocess.check_output(args, text=True).strip()

def down(v, a):
    return v & -a

def up(v, a):
    return down(v + a - 1, a)

cfg = dict(line.split('=', 1) for line in (out/'.config').read_text().splitlines()
           if line.startswith('CONFIG_') and '=' in line)
for option in ('VIDEO', 'TRACE', 'BOOTSTAGE', 'BLOBLIST'):
    assert cfg.get('CONFIG_' + option) != 'y', option
assert int(cfg['CONFIG_SYS_MEM_TOP_HIDE'], 0) == 0
assert cfg['CONFIG_POSITION_INDEPENDENT'] == 'y'
assert cfg['CONFIG_INIT_SP_RELATIVE'] == 'y'
base, size = map(lambda x: int(x, 16), read('fdtget', '-t', 'x',
                 str(out/'dts/dt.dtb'), '/memory', 'reg').split())
assert (base, size) == (0x48000000, 128*MiB)
top = base + size

nm = read('aarch64-linux-gnu-nm', '-n', str(out/'u-boot'))
sym = {m[2]: int(m[1], 16) for m in re.finditer(r'^([0-9a-f]+) \w (\w+)$', nm, re.M)}
assert sym['_start'] == 0
bss_start, bss_end = sym['__bss_start'], sym['__bss_end']
binary = (out/'u-boot.bin').stat().st_size
dtb = (out/'dts/dt.dtb').stat().st_size
assert binary == bss_start + dtb
offsets = (out/'include/generated/generic-asm-offsets.h').read_text()
def struct_size(name):
    return int(re.search(r'^#define '+name+r' (\d+)', offsets, re.M)[1])
gd = struct_size('GENERATED_GBL_DATA_SIZE')
bd = struct_size('GENERATED_BD_INFO_SIZE')
early_heap = int(cfg['CONFIG_SYS_MALLOC_F_LEN'], 0)
heap = int(cfg['CONFIG_SYS_MALLOC_LEN'], 0)
sp = down(bss_start + int(cfg['CONFIG_SYS_INIT_SP_BSS_OFFSET'], 0), 16)
early_sp = down(sp - early_heap - gd, 16)
assert early_sp > max(binary, bss_end)
# Model the reviewed get_page_table_size() recursive count for the two
# identity map ranges. This is a source model, not a measured runtime value.
text = (source/'arch/arm/mach-mediatek/mt6735/init.c').read_text()
maps = [(int(a,16), int(a,16)+int(s,16)) for a,s in
        re.findall(r'\.virt = (0x[0-9a-f]+)UL,\s*\.phys = 0x[0-9a-f]+UL,\s*\.size = (0x[0-9a-f]+)UL', text)]
assert maps == [(base, top), (0, 0x40000000)], maps
def count(addr, level, limit):
    width = 1 << (12+9*(3-level))
    end = addr+width
    kind = 0
    for a,b in maps:
        start, stop = max(addr,a), min(end,b)
        if start <= stop:
            if (start % width or stop % width or level <= 0):
                kind = 2
                break
            kind = 1
    if kind != 2:
        return 0
    assert level < 3
    sub = width//512
    return 1+sum(count(n,level+1,limit) for n in range(addr,min(end,limit),sub))
tables = (2*count(0,0,1<<32)+4)*4096
reloc = down(top-tables,65536)
reloc = down(reloc-bss_end,4096)
heap_bottom = down(reloc-heap,16)
assert '#define CONFIG_SYS_NONCACHED_MEMORY SZ_1M' in (out/'u-boot.cfg').read_text()
nc_bottom = up(heap_bottom,2*MiB)-2*MiB-up(MiB,2*MiB)
new_sp = down(down(down(nc_bottom-bd,16)-gd,16)-up(dtb,32)-16,16)
# 1 MiB runtime stack allowance is an explicit engineering budget,
# not a runtime measurement or a proven maximum.
bottom = new_sp-MiB
assert top-bottom <= 16*MiB
kernel = (stage/'PIO.BIN').read_bytes()
assert kernel[56:60] == b'ARM\x64'
image_size = struct.unpack_from('<Q',kernel,16)[0]
assert image_size >= len(kernel)
kernel_ram = max(image_size,len(kernel))
initrd = (stage/'INITRD.GZ').stat().st_size
linux_dtb = (stage/'BOARD.DTB').stat().st_size
# Compare footprint totals only, not a physical loading plan.
payload_bytes = kernel_ram+initrd+linux_dtb
assert payload_bytes+16*MiB+2*MiB <= size
for name,value in [('RAM',size),('raw U-Boot',binary),
                   ('monitor including BSS',bss_end),('initial SP offset',sp),
                   ('early C SP offset',early_sp),('page table budget',tables),
                   ('modeled top reservation incl. 1MiB stack',top-bottom),
                   ('kernel Image footprint',kernel_ram),
                   ('initrd',initrd),('Linux DTB',linux_dtb),
                   ('remaining after 16MiB+2MiB boot budget and payloads',
                    size-18*MiB-payload_bytes)]:
    print(f'{name}: {value} bytes ({value/MiB:.3f} MiB)')
print('OFFLINE_RAM_BUDGET_OK')
