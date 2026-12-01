#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/ram-exec
for name in ram-marker ram-cpu-info ram-native-test ram-alias-test ram-checksum; do
    arm-none-eabi-as -o "build/ram-exec/$name.o" "payloads/$name.S"
    arm-none-eabi-objcopy -O binary -j .text "build/ram-exec/$name.o" "build/ram-exec/$name.bin"
    arm-none-eabi-objdump -d "build/ram-exec/$name.o"
done
