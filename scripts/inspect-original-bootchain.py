#!/usr/bin/env python3
"""Read-only inspection of local UFI firmware dumps; never accesses a device."""
import argparse, hashlib, pathlib, struct, zlib
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('dump',type=pathlib.Path,nargs='+')
args=p.parse_args()
for path in args.dump:
    print('\nDUMP',path)
    with path.open('rb') as f:
        f.seek(512); h=f.read(512)
        assert h[:8]==b'EFI PART','GPT magic missing'
        size,crc=struct.unpack_from('<II',h,12)
        assert 92<=size<=512
        check=bytearray(h[:size]);check[16:20]=bytes(4)
        assert zlib.crc32(check)==crc,'GPT header CRC mismatch'
        lba,count,entry_size,crc=struct.unpack_from('<QIII',h,72)
        assert 0<count<=256 and 128<=entry_size<=1024
        f.seek(lba*512);t=f.read(count*entry_size)
        assert len(t)==count*entry_size and zlib.crc32(t)==crc,'GPT entries CRC mismatch'
        print('GPT_CRC_OK')
        for i in range(count):
            e=t[i*entry_size:(i+1)*entry_size]
            if not any(e[:16]):continue
            name=e[56:128].decode('utf-16le',errors='replace').rstrip('\0')
            if name not in ('lk','tee1','tee2'):continue
            a,b=struct.unpack_from('<QQ',e,32);length=(b-a+1)*512
            assert 0<length<=16*1024*1024
            f.seek(a*512);data=f.read(length);assert len(data)==length
            print(name,hex(a*512),length,'SHA256',hashlib.sha256(data).hexdigest())
            assert data[:4]==bytes.fromhex('88168858'),'MTK image magic missing'
            n=struct.unpack_from('<I',data,4)[0];assert 0<n<=length-512
            body=data[512:512+n]
            print('  MTK payload',n,'SHA256',hashlib.sha256(body).hexdigest())
            if name=='lk':
                positions=[hex(j) for j in range(0,len(body)-3,4) if body[j:j+4]==struct.pack('<I',0x82000200)]
                print('  AArch64 service literal offsets',positions,'fastboot strings',b'download:' in body and b'boot\0' in body)
            else:
                assert struct.unpack_from('<II',body)==(0x20544545,0x204d544b)
                off=struct.unpack_from('<I',body,8)[0];n2=struct.unpack_from('<I',body,20)[0]
                assert off+n2==len(body)
                print('  ATF body',n2,'SHA256',hashlib.sha256(body[off:]).hexdigest())
