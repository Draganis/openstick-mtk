#!/usr/bin/env python3
"""Compare independent local firmware reads; never modify a source or approve execution."""
import argparse, collections, hashlib, pathlib
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('filename',choices=['WIFI_RAM_CODE_6735','ROMv2_lm_patch_1_0_hdr.bin'])
p.add_argument('passes',type=int,nargs='+')
a=p.parse_args(); assert len(set(a.passes))==len(a.passes) and len(a.passes)>=2
root=pathlib.Path('build/original-radio');mark=bytes.fromhex('deadadde')
arr=[(root/f'pass{i}'/a.filename).read_bytes() for i in a.passes]
assert len(set(map(len,arr)))==1 and len(arr[0])>0
for i,b in zip(a.passes,arr): print('PASS',i,hashlib.sha256(b).hexdigest(),'marker',b.count(mark))
ambiguous=[];out=bytearray();minvotes=len(arr);different=0
for off in range(0,len(arr[0]),512):
 c=collections.Counter(b[off:off+512] for b in arr);different+=len(c)>1
 good=[(b,k) for b,k in c.most_common() if mark not in b]
 if not good or good[0][1]<2 or (len(good)>1 and good[0][1]==good[1][1]):ambiguous.append(off);continue
 b,k=good[0];minvotes=min(minvotes,k);out.extend(b)
print('DIFFERENT_BLOCKS',different,'AMBIGUOUS_OFFSETS',ambiguous,'MINIMUM_VOTES',minvotes)
if not ambiguous:
 q=root/'reconstructed-candidates';q.mkdir(exist_ok=True);(q/a.filename).write_bytes(out)
 print('CANDIDATE_ONLY',hashlib.sha256(out).hexdigest(),'MATCHING_FULL_PASSES',[i for i,b in zip(a.passes,arr) if b==out])
else: raise SystemExit(2)
