#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/boot-ram
flags=(-mcpu=cortex-a53 -marm -mno-unaligned-access -Os -ffreestanding -fno-builtin -fno-stack-protector -fno-unwind-tables -fno-asynchronous-unwind-tables -nostdlib -Wl,-T,payloads/sd-native.ld,--build-id=none)
for name in audit alias; do
 arm-none-eabi-gcc "${flags[@]}" -o "build/boot-ram/$name.elf" "payloads/boot-ram-$name.c"
 arm-none-eabi-objcopy -O binary "build/boot-ram/$name.elf" "build/boot-ram/$name.bin"
done
arm-none-eabi-gcc "${flags[@]}" -Wl,-e,fat_entry -o build/boot-ram/sha256.elf payloads/fat32-entry.S payloads/boot-ram-sha256.c
arm-none-eabi-objcopy -O binary build/boot-ram/sha256.elf build/boot-ram/sha256.bin

arm-none-eabi-gcc "${flags[@]}" -DBOOT_KERNEL_SIZE=19413000u -Wl,-e,fat_entry -o build/boot-ram/sha256-pio.elf payloads/fat32-entry.S payloads/boot-ram-sha256.c
arm-none-eabi-objcopy -O binary build/boot-ram/sha256-pio.elf build/boot-ram/sha256-pio.bin
