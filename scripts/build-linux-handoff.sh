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
