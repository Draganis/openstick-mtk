#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/boot-ram
div=${1:-32}
[[ $div == 8 || $div == 16 || $div == 32 ]]
arm-none-eabi-gcc -DSD_BOOT_DIV="$div" -DSD_FAT32 -DSD_BOOT_DEST -mcpu=cortex-a53 -marm -mno-unaligned-access -Os -ffreestanding -fno-builtin -fno-stack-protector -fno-unwind-tables -fno-asynchronous-unwind-tables -nostdlib -Wl,-T,payloads/sd-native.ld,--build-id=none,-e,fat_entry -o build/boot-ram/load.elf payloads/fat32-entry.S payloads/sd-native.c -lgcc
arm-none-eabi-objcopy -O binary build/boot-ram/load.elf build/boot-ram/load.bin
arm-none-eabi-size build/boot-ram/load.elf
