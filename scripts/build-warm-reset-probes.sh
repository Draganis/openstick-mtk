#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
p=build/aarch64-probe
mkdir -p "$p"
for pair in 'warm-reset-state state' 'warm-reset-register-test regtest' 'warm-reset-roundtrip-a32 warm-reset-roundtrip-a32' 'warm-reset-resume-a32 warm-reset-resume-a32' 'warm-reset-a32-only warm-reset-a32-only'; do
 read -r src dst <<< "$pair"
 arm-none-eabi-as -o "$p/$dst.o" "payloads/$src.S"
 arm-none-eabi-objcopy -O binary -j .text "$p/$dst.o" "$p/$dst.bin"
done
aarch64-linux-gnu-as -o "$p/warm-reset-roundtrip-a64.o" payloads/warm-reset-roundtrip-a64.S
aarch64-linux-gnu-objcopy -O binary -j .text "$p/warm-reset-roundtrip-a64.o" "$p/warm-reset-roundtrip-a64.bin"
