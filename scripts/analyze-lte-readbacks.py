#!/usr/bin/env python3
"""Offline consensus and footer inspection. Never write an incomplete image.

The known structured eMMC error marker is rejected at sector start. A matching
read from this card is evidence of repeatability, not an authentic vendor hash.
No combination of distinct firmware variants or old inconsistent flash dumps.
"""
import argparse
import collections
import hashlib
import json
import pathlib
import struct

SECTOR = 512
REPEATS = 16
MARK = bytes.fromhex("deadadde")
SIZES = {
    "modem_1_lwg_n.img": 9617524,
    "modem_1_ltg_n.img": 8642748,
    "dsp_1_lwg_n.bin": 1411752,
    "dsp_1_ltg_n.bin": 1411752,
}

def footer(blob, expected_type):
    # Packed md_check_header_v3, pinned mt_ccci_common.h.
    if len(blob) < 284 or struct.unpack_from("<I", blob, len(blob)-4)[0] != 284:
        raise ValueError("unexpected footer length")
    h = blob[-284:]
    if h[:12] != b"CHECK_HEADER":
        raise ValueError("missing footer magic")
    version, product, image_type = struct.unpack_from("<III", h, 12)
    if (version, product, image_type) != (3, 2, expected_type):
        raise ValueError("unexpected version/product/type")
    if h[24:40].split(b"\0")[0] != b"MT6735_S00" or h[168] != 1:
        raise ValueError("platform or MD system mismatch")
    mem, image, rpc, dsp_off, dsp_size = struct.unpack_from("<IIIII", h, 172)
    # The two recovered modem headers report md_img_size 512 bytes below file size.
    # The vendor loader allows md_img_size <= bytes read.
    if not (0 < image <= len(blob) <= mem and dsp_off % 65536 == 0
            and 0 < dsp_size <= mem - dsp_off and image <= dsp_off):
        raise ValueError("invalid image/DSP layout")
    return dict(header_version=version, product=product, image_type=image_type,
                platform="MT6735_S00", md_system=h[168],
                build_time=h[40:104].split(b"\0")[0].decode("ascii"),
                build_version=h[104:168].split(b"\0")[0].decode("ascii"),
                memory_bytes=mem, image_bytes=image, rpc_secure_mem=rpc,
                dsp_offset=dsp_off, dsp_region_bytes=dsp_size,
                footer_sha256=hashlib.sha256(h).hexdigest())

def targeted(root, lists, size):
    result = collections.defaultdict(list)
    for indices, samples in lists:
        lp, bp = root / indices, root / samples
        if not lp.exists() and not bp.exists():
            continue
        t = [int(x) for x in lp.read_text().splitlines()]
        if t != sorted(set(t)) or not t or t[0] < 0 or t[-1] >= (size+511)//512:
            raise ValueError("invalid sector list")
        data = bp.read_bytes()
        if len(data) != len(t)*REPEATS*SECTOR:
            raise ValueError("incomplete targeted read batch")
        for j, index in enumerate(t):
            for r in range(REPEATS):
                pos = (j*REPEATS+r)*SECTOR
                result[index].append(data[pos:pos+SECTOR])
    return result

def consensus(passes, extra, size):
    if len(passes)<2 or any(len(b)!=size for b in passes):
        raise ValueError("missing or wrong-length full read")
    counts = dict(confirmed=0,single=0,missing=0,conflict=0)
    unresolved = []
    data = bytearray()
    for pos in range(0,size,SECTOR):
        idx = pos//SECTOR
        length = min(SECTOR,size-pos)
        blocks = [b[pos:pos+length] for b in passes] + [b[:length] for b in extra.get(idx,[])]
        good = [b for b in blocks if not b.startswith(MARK)]
        if not good: status="missing"
        elif len(set(good))!=1: status="conflict"
        elif len(good)<2: status="single"
        else: status="confirmed"
        counts[status]+=1
        if status=="confirmed": data.extend(good[0])
        else: unresolved.append(idx)
    # No zero-filled partial image or executable candidate emitted.
    candidate = bytes(data) if not unresolved else None
    return counts,unresolved,candidate

def selftest():
    a,b,c = b"A"*512,b"B"*512,b"C"*512
    bad=MARK+b"X"*508
    h,u,data=consensus([a+b+bad,a+bad+c],{1:[b],2:[c]},1536)
    assert h["confirmed"]==3 and data==a+b+c and not u
    h,u,data=consensus([a+b+bad,a+bad+bad],{},1536)
    assert h["single"]==1 and h["missing"]==1 and data is None and u==[1,2]
    h,u,data=consensus([a,b],{},512)
    assert h["conflict"]==1 and data is None
    print("PASS: complete consensus, missing/single/conflicting sectors refused")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root",nargs="?",type=pathlib.Path,default=pathlib.Path("build/lte-firmware"))
    ap.add_argument("--selftest",action="store_true")
    args=ap.parse_args()
    if args.selftest: selftest(); return
    root=args.root
    reports={}
    for name,size in SIZES.items():
        paths=sorted(root.glob("pass*/"+name))
        passes=[p.read_bytes() for p in paths]
        batches=[]
        if name=="modem_1_lwg_n.img":
            batches=[("lwg-target-sectors.txt","lwg-target-samples.bin")]+[
                (f"lwg-target-round{i}.txt",f"lwg-target-round{i}.bin") for i in (2,3,4)]
        elif name=="dsp_1_lwg_n.bin":
            batches=[("lwg-dsp-target.txt","lwg-dsp-target.bin")]
        extra=targeted(root,batches,size)
        counts,unresolved,candidate=consensus(passes,extra,size)
        report=dict(bytes=size,full_reads=len(passes),targeted_reads=sum(map(len,extra.values())),
                    **counts,repeatability_complete=candidate is not None)
        if name.startswith("modem"):
            # Inspect only if at least two complete footer copies agree.
            tails=collections.Counter(b[-284:] for b in passes)
            tail,n=tails.most_common(1)[0]
            if n>=2:
                matching=next(b for b in passes if b[-284:]==tail)
                report["footer"]=footer(matching,5 if "_lwg_" in name else 6)
        if candidate is not None:
            report["consensus_sha256"]=hashlib.sha256(candidate).hexdigest()
        reports[name]=report
        (root/(name+".unresolved.txt")).write_text("".join(f"{i}\n" for i in unresolved))
    print(json.dumps(reports,indent=2))
if __name__=="__main__":
    main()
