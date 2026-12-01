#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
p=build/linux-first-boot
mkdir -p "$p"
printf '%s  %s\n' 89618d436a1c93dbdfc38f726ff7df44f4f2284f6d186fd3ebe5a88a8e9464b9 build/sd-staging/BOARD.DTB | sha256sum -c -
cp build/sd-staging/BOARD.DTB "$p/board.dtb"
fdtput -t x "$p/board.dtb" /chosen linux,initrd-start 0 0x4a000000
fdtput -t x "$p/board.dtb" /chosen linux,initrd-end 0 0x4a1b7f9e
fdtput -t s "$p/board.dtb" /chosen bootargs 'console=ttyS0,115200 rdinit=/init maxcpus=1 nokaslr'
fdtput -r "$p/board.dtb" /psci
for i in 0 1 2 3; do
 fdtput -d "$p/board.dtb" /cpus/cpu@$i enable-method
 fdtput -d "$p/board.dtb" /cpus/cpu@$i cpu-release-addr
done
fdtput -t x "$p/board.dtb" /memory@40000000 reg 0 0x48000000 0 0x08000000
fdtput -t s "$p/board.dtb" /chosen bootargs 'console=ttyS0,115200 earlycon rdinit=/init maxcpus=1 nokaslr cpuidle.off=1 clk_ignore_unused pd_ignore_unused loglevel=8'
fdtput -c "$p/board.dtb" /memory@48000000
fdtput -t s "$p/board.dtb" /memory@48000000 device_type memory
fdtput -t x "$p/board.dtb" /memory@48000000 reg 0 0x48000000 0 0x08000000
fdtput -r "$p/board.dtb" /memory@40000000
printf '%s  %s\n' 9f1fadb7f3edb399695f801434651eb2c149d72731a9dfc9154888c7f9b4082f "$p/board.dtb" | sha256sum -c -
