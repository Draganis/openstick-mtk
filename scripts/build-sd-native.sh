#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/sd-native
sectors=${1:-32}
[[ $sectors == 32 || $sectors == 128 || $sectors == 256 ]]
arm-none-eabi-gcc -DSD_RUN_SECTORS="$sectors" -mcpu=cortex-a53 -marm -Os -ffreestanding -fno-builtin -fno-stack-protector -fno-unwind-tables -fno-asynchronous-unwind-tables -nostdlib -Wl,-T,payloads/sd-native.ld,--build-id=none -o build/sd-native/sd-native.elf payloads/sd-native.c
arm-none-eabi-objcopy -O binary build/sd-native/sd-native.elf build/sd-native/sd-native.bin
arm-none-eabi-nm -n build/sd-native/sd-native.elf
