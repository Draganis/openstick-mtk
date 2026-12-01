#!/usr/bin/env python3
# Diagnostic only: a failed single-sector read returns a 4-byte error code.
# Offsets are relative to the exact upstream Stage2 image below.
import hashlib, pathlib, subprocess, tempfile, sys
src=pathlib.Path(sys.argv[1]); dst=pathlib.Path(sys.argv[2]); data=bytearray(src.read_bytes())
assert hashlib.sha256(data).hexdigest()=='94e3e2ffbe1b36e48f7b5a6adb0371c651adba44860af3f4126e6f1091908fdf'
# Thumb BL at 0x222 targets Thumb function 0x598; no ARM state switch.
# Both success and failure return to the command loop: single-sector only.
assert data[0x21e:0x228].hex() == '039800f088ff0136f1e7'
assert data[0x232:0x234].hex() == 'f7e7'
patch=bytes.fromhex('0146204600f0b9f940e7')
data[0x232:0x234]=bytes.fromhex('3ae7')
data[0x21e:0x228]=patch; dst.write_bytes(data); print('SHA256',hashlib.sha256(data).hexdigest())
