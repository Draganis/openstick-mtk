#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
p=build/sram-probe
mkdir -p "$p"
for f in warm-reset-roundtrip-a32 warm-reset-resume-a32 warm-reset-a32-only el2-start-a32; do
 arm-none-eabi-as -o "$p/$f.o" "payloads/sram-$f.S"
 arm-none-eabi-objcopy -O binary -j .text "$p/$f.o" "$p/$f.bin"
done
for f in warm-reset-roundtrip-a64 el2-handoff-a64 el2-lower-a64 el3-vectors-a64 el3-handler-a64 el2-dram-a64; do
 aarch64-linux-gnu-as -o "$p/$f.o" "payloads/sram-$f.S"
 aarch64-linux-gnu-objcopy -O binary -j .text "$p/$f.o" "$p/$f.bin"
done
