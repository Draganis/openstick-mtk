#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
p=build/linux-first-boot
mkdir -p "$p"
arm-none-eabi-as -o "$p/start.o" payloads/sram-linux-start-a32.S
arm-none-eabi-objcopy -O binary -j .text "$p/start.o" "$p/start.bin"
for f in el3 el2 el3-handler el2-vectors el2-handler; do
 aarch64-linux-gnu-as -o "$p/$f.o" "payloads/sram-linux-$f-a64.S"
 aarch64-linux-gnu-objcopy -O binary -j .text "$p/$f.o" "$p/$f.bin"
done
aarch64-linux-gnu-as -o "$p/el3-vectors.o" payloads/sram-el3-vectors-a64.S
aarch64-linux-gnu-objcopy -O binary -j .text "$p/el3-vectors.o" "$p/el3-vectors.bin"
wc -c "$p"/*.bin
mkdir -p "$p/trace"
aarch64-linux-gnu-as -o "$p/trace/handler.o" payloads/sram-linux-trace-el3-handler-a64.S
aarch64-linux-gnu-objcopy -O binary -j .text "$p/trace/handler.o" "$p/trace/handler.bin"
mkdir -p "$p/count"
for f in count-initcall count-el3 count-vectors; do
 aarch64-linux-gnu-as -o "$p/count/$f.o" "payloads/sram-linux-$f-a64.S"
 if [[ $f == count-vectors ]]; then
  aarch64-linux-gnu-ld -Ttext=0x21e000 -o "$p/count/$f.elf" "$p/count/$f.o"
  aarch64-linux-gnu-objcopy -O binary -j .text "$p/count/$f.elf" "$p/count/$f.bin"
 else
  aarch64-linux-gnu-objcopy -O binary -j .text "$p/count/$f.o" "$p/count/$f.bin"
 fi
done
python3 - <<'PY'
import pathlib,struct
p=pathlib.Path('build/linux-first-boot/count');b=(p/'count-vectors.bin').read_bytes();assert len(b)==2048
for off in range(0,2048,128):
 i=struct.unpack_from('<I',b,off)[0];assert i>>26==5 and off+(i&0x3ffffff)*4==0x1500
assert (p/'count-initcall.bin').stat().st_size<=256
assert (p/'count-el3.bin').stat().st_size<=1024
print('COUNT_HANDLER_AND_VECTOR_BOUNDS_OK')
PY

# Deferred worker handler is larger than the original 256-byte slot.
aarch64-linux-gnu-as -o "$p/count/deferred-count.o" payloads/sram-linux-deferred-count-a64.S
aarch64-linux-gnu-objcopy -O binary -j .text "$p/count/deferred-count.o" "$p/count/deferred-count.bin"
aarch64-linux-gnu-as -o "$p/count/deferred-vectors.o" payloads/sram-linux-deferred-vectors-a64.S
aarch64-linux-gnu-ld -Ttext=0x21e000 -o "$p/count/deferred-vectors.elf" "$p/count/deferred-vectors.o"
aarch64-linux-gnu-objcopy -O binary -j .text "$p/count/deferred-vectors.elf" "$p/count/deferred-vectors.bin"
python3 - <<'PY2'
import pathlib,struct
p=pathlib.Path('build/linux-first-boot/count');b=(p/'deferred-vectors.bin').read_bytes();assert len(b)==2048
for off in range(0,2048,128):
 i=struct.unpack_from('<I',b,off)[0];assert i>>26==5 and off+(i&0x3ffffff)*4==0x1b00
assert (p/'deferred-count.bin').stat().st_size<=512
print('DEFERRED_HANDLER_AND_VECTOR_BOUNDS_OK')
PY2

aarch64-linux-gnu-as --defsym BOOT_IMAGE_END=0x49283808 -o "$p/el2-pio.o" payloads/sram-linux-el2-a64.S
aarch64-linux-gnu-objcopy -O binary -j .text "$p/el2-pio.o" "$p/el2-pio.bin"
