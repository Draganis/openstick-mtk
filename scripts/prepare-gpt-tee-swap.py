#!/usr/bin/env python3
"""Offline-only GPT name swap from verified live reads. No block device access."""
import argparse, hashlib, json, pathlib, stat, struct, zlib
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('source',type=pathlib.Path,help='directory containing two reads of each GPT region')
p.add_argument('output',type=pathlib.Path)
a=p.parse_args()
regions={'primary':(0,4096),'backup-table':(0x6ff80000,3072),'backup-header':(0x6ffffe00,512)}
def sha(b):return hashlib.sha256(b).hexdigest()
def load(name,size):
    v=[]
    for i in (1,2):
        path=a.source/f'gpt-live-{name}-{i}.bin'
        assert stat.S_ISREG(path.stat().st_mode),'Not a regular file'
        v.append(path.read_bytes())
    assert len(v[0])==size and v[0]==v[1],f'Unstable {name}'
    return v[0]
old={n:load(n,s) for n,(_,s) in regions.items()}
def parse(h,t,current,alternate,table_lba):
    assert h[:8]==b'EFI PART'
    size,crc=struct.unpack_from('<II',h,12);assert 92<=size<=512
    temp=bytearray(h[:size]);temp[16:20]=bytes(4)
    assert zlib.crc32(temp)==crc
    assert struct.unpack_from('<QQ',h,24)==(current,alternate)
    lba,count,es,crc=struct.unpack_from('<QIII',h,72)
    assert (lba,count,es)==(table_lba,23,128)
    assert len(t)>=count*es and zlib.crc32(t[:count*es])==crc
    entries={}
    for i in range(count):
        e=t[i*es:(i+1)*es]
        if not any(e[:16]):continue
        name=e[56:128].decode('utf-16le').rstrip('\0')
        assert name not in entries
        entries[name]=(i,*struct.unpack_from('<QQ',e,32))
    return entries
primary_h=old['primary'][512:1024];primary_t=old['primary'][1024:4096]
backup_h=old['backup-header'];backup_t=old['backup-table']
assert primary_t[:2944]==backup_t[:2944]
entries=parse(primary_h,primary_t,1,0x37ffff,2)
assert entries==parse(backup_h,backup_t,0x37ffff,1,0x37fc00)
assert entries['tee1']==(14,196608,206847) and entries['tee2']==(15,206848,217087)
def swap(t):
    b=bytearray(t)
    i,j=(14*128+56,15*128+56)
    b[i:i+72],b[j:j+72]=t[j:j+72],t[i:i+72]
    return bytes(b)
def header(h,t):
    b=bytearray(h);struct.pack_into('<I',b,88,zlib.crc32(t[:2944]));b[16:20]=bytes(4)
    struct.pack_into('<I',b,16,zlib.crc32(b[:struct.unpack_from('<I',b,12)[0]]));return bytes(b)
pt,bt=swap(primary_t),swap(backup_t)
ph,bh=header(primary_h,pt),header(backup_h,bt)
new={'primary':old['primary'][:512]+ph+pt,'backup-table':bt,'backup-header':bh}
expected=dict(entries);expected['tee1'],expected['tee2']=entries['tee2'],entries['tee1']
assert parse(ph,pt,1,0x37ffff,2)==parse(bh,bt,0x37ffff,1,0x37fc00)==expected
assert swap(pt)==primary_t and swap(bt)==backup_t
assert header(ph,primary_t)==primary_h and header(bh,backup_t)==backup_h
assert new['primary'][:512]==old['primary'][:512]
a.output.mkdir(parents=True,exist_ok=False)
manifest={'status':'offline only; not flashed','entries_before':entries,'entries_after':expected,'regions':{}}
for n,(offset,size) in regions.items():
    diffs=[i for i in range(size) if old[n][i]!=new[n][i]]
    for label,b in [('original',old[n]),('candidate',new[n])]:
        (a.output/f'{label}-{n}.bin').write_bytes(b)
    sectors=sorted({i//512 for i in diffs})
    manifest['regions'][n]={'offset':hex(offset),'length':size,'original_sha256':sha(old[n]),'candidate_sha256':sha(new[n]),'changed_bytes':len(diffs),'changed_sector_offsets':[hex(offset+i*512) for i in sectors]}
    for i in sectors:
        (a.output/f'original-sector-{offset+i*512:08x}.bin').write_bytes(old[n][i*512:(i+1)*512])
        (a.output/f'candidate-sector-{offset+i*512:08x}.bin').write_bytes(new[n][i*512:(i+1)*512])
(a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest['regions'],indent=2));print('GPT_TEE_SWAP_OFFLINE_OK')
