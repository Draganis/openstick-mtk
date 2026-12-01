#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/fat32-test
arm-none-eabi-gcc -DSD_FAT32 -mcpu=cortex-a53 -marm -mno-unaligned-access -Os -ffreestanding -fno-builtin -fno-stack-protector -fno-unwind-tables -fno-asynchronous-unwind-tables -nostdlib -Wl,-T,payloads/sd-native.ld,--build-id=none,-e,fat_entry -o build/fat32-test/native.elf payloads/fat32-entry.S payloads/sd-native.c -lgcc
arm-none-eabi-objcopy -O binary build/fat32-test/native.elf build/fat32-test/native.bin
arm-none-eabi-size build/fat32-test/native.elf
