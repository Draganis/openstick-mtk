#!/usr/bin/env python3
"""Offline WMT multi-patch planner; never sends data or approves firmware execution."""
import argparse, dataclasses, hashlib, pathlib, struct

MARK = bytes.fromhex('deadadde')
ACK = bytes.fromhex('8040050002010100000000')
@dataclasses.dataclass(frozen=True)
class Header:
    build: bytes
    platform: bytes
    hw: int
    sw: int
    total: int
    sequence: int
    raw_address: bytes

def header(data):
    if len(data) <= 28: raise ValueError('truncated patch')
    hw, sw = struct.unpack_from('>HH', data, 20)
    total, sequence = data[24] >> 4, data[24] & 15
    if not 1 <= sequence <= total: raise ValueError('invalid patch count/sequence')
    return Header(data[:16], data[16:20], hw, sw, total, sequence, data[24:28])

def ordered_set(blobs, expected_hw=0x8a00, expected_sw=0x8a00):
    entries = sorted(((header(b), b) for b in blobs), key=lambda x:x[0].sequence)
    if not entries: raise ValueError('empty set')
    h = entries[0][0]
    if (h.hw, h.sw) != (expected_hw, expected_sw):
        raise ValueError("unexpected hardware/ROM version")
    if h.total != len(entries) or [a.sequence for a,_ in entries] != list(range(1,h.total+1)):
        raise ValueError('incomplete or duplicate patch set')
    for a,b in entries:
        if (a.build,a.platform,a.hw,a.sw,a.total)!=(h.build,h.platform,h.hw,h.sw,h.total):
            raise ValueError('mixed patch set')
        if MARK in b: raise ValueError('known eMMC corruption marker; refuse')
    return entries

def stp(payload):
    n=len(payload)
    if not 0<n<=4095: raise ValueError('invalid STP payload length')
    return bytes((0x80,0x40|(n>>8),n&255,0))+payload+b'\0\0'

def launcher_address(h):
    """Original launcher Thumb code 0x2c30..0x2c40 and 0x2c7c..0x2c86."""
    return b"\0" + h.raw_address[1:]

def address_frames(launcher_address):
    """MT6735 E1 reference templates; caller supplies independently verified launcher bytes."""
    if len(launcher_address) != 4:
        raise ValueError('expected four launcher address bytes')
    prefix = bytes.fromhex('0108100001010001')
    mask = b'\xff' * 4
    return (stp(prefix + struct.pack('<II', 0x02090240, 0) + mask),
            stp(prefix + struct.pack('<I', 0x020904c8) + launcher_address + mask))

ADDRESS_ACK = bytes.fromhex('8040080002080400000000010000')
RESET_FRAME = bytes.fromhex('8040050001070100040000')
RESET_ACK = bytes.fromhex('8040050002070100000000')

def fragments(body):
    if not body: raise ValueError('empty body')
    for off in range(0,len(body),1000):
        chunk=body[off:off+1000]
        flag=3 if off+len(chunk)==len(body) else (1 if off==0 else 2)
        yield stp(b'\x01\x01'+struct.pack('<H',len(chunk)+1)+bytes((flag,))+chunk)

def decode(frame):
    if len(frame)<12 or frame[0]!=0x80 or frame[1]>>4!=4 or frame[3] or frame[-2:]!=b'\0\0': raise ValueError('bad STP')
    n=((frame[1]&15)<<8)|frame[2];w=frame[4:-2]
    if len(w)!=n or w[:2]!=b'\x01\x01' or struct.unpack_from('<H',w,2)[0]!=len(w)-4 or w[4] not in (1,2,3) or not 1<=len(w[5:])<=1000: raise ValueError('bad WMT fragment')
    return w[4],w[5:]

def accept_ack(reply):
    if reply!=ACK: raise ValueError('patch ACK mismatch; stop')

def synthetic(n, seq):
    return b'20160622173251a\n1549'+struct.pack('>HH',0x8a00,0x8a00)+bytes((0x20|seq,0,0,0))+bytes((i%251 for i in range(n)))

def selftest():
    assert address_frames(bytes.fromhex("12345678")) == (bytes.fromhex("8040140001081000010100014002090200000000ffffffff0000"), bytes.fromhex("804014000108100001010001c804090212345678ffffffff0000"))
    assert stp(bytes.fromhex("0208040000000001")) == ADDRESS_ACK
    assert stp(bytes.fromhex("0107010004")) == RESET_FRAME
    assert stp(bytes.fromhex("0207010000")) == RESET_ACK
    assert launcher_address(header(synthetic(10,1)[:24]+bytes.fromhex("21000ef0")+b"x")) == bytes.fromhex("00000ef0")
    assert launcher_address(header(synthetic(10,2)[:24]+bytes.fromhex("22000600")+b"x")) == bytes.fromhex("00000600")
    entries=ordered_set([synthetic(123388,2),synthetic(50272,1)])
    total=0
    for h,b in entries:
        frames=list(fragments(b[28:]));d=[decode(f) for f in frames]
        assert b''.join(x for _,x in d)==b[28:]
        assert [f for f,_ in d]==[1]+[2]*(len(d)-2)+[3]
        for f in frames: accept_ack(ACK);total+=len(f)
        print('SYNTHETIC',h.sequence,'fragments',len(frames),'body',len(b)-28,'wire_bytes',sum(map(len,frames)))
    assert len(list(fragments(b'x')))==1 and decode(next(fragments(b'x')))==(3,b'x')
    for bad in (b'',ACK[:-1],ACK[:8]+b'\x01'+ACK[9:]):
        try: accept_ack(bad)
        except ValueError: pass
        else: raise AssertionError('bad ACK accepted')
    for bad in ([synthetic(10,1)], [synthetic(10,1),synthetic(10,1)], [synthetic(10,1)+MARK,synthetic(10,2)]):
        try: ordered_set(bad)
        except ValueError: pass
        else: raise AssertionError('bad patch set accepted')
    print('OFFLINE_SELFTEST_OK',total,'wire bytes; missing/duplicate/corrupt/ACK rejection passed')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('paths',type=pathlib.Path,nargs='*');p.add_argument('--selftest',action='store_true');a=p.parse_args()
    if a.selftest: selftest()
    if a.paths:
        blobs=[x.read_bytes() for x in a.paths]
        for path,b in zip(a.paths,blobs):
            h=header(b);print(path.name,h,'size',len(b),'sha256',hashlib.sha256(b).hexdigest(),'markers',b.count(MARK))
        try: entries=ordered_set(blobs)
        except ValueError as e: print('BLOCKED:',e);return 2
        for h,b in entries: print('OFFLINE PLAN ONLY',h.sequence,'fragments',sum(1 for _ in fragments(b[28:])), 'launcher_address',launcher_address(h).hex())
        print('Launcher address transformation derived from original static code. No transport or execution approval.')
    return 0
if __name__=='__main__':raise SystemExit(main())
