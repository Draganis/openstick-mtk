# U-Boot bring-up for HiLAN UFI6735W V1.1

## Status: 2026-12-04

Offline compilation successful.
Hardware execution and autonomous cold boot not yet verified.

## Upstream reference

Repository:
https://gitlab.com/mt6735-mainline/u-boot.git

Branch:
mt6735-staging

Pinned revision:
3d74bf168618b78567c31b3f4ec96430f3b565c8

Compiler:
aarch64-linux-gnu-gcc 15.2.0

## Reference build

The original mt6735_defconfig build failed during linking
because reset_cpu() was defined twice.

Disabling CONFIG_SYSRESET resolved the conflict while
retaining the existing MT6735-specific reset implementation.

The raw U-Boot binary builds successfully.

MediaTek image packaging remains unresolved because
CONFIG_TEXT_BASE is zero and mkimage requires a load address.

## UFI-specific configuration

The board-specific device tree is located at:

boards/ufi6735w-u-boot.dts

Changes compared to the reference configuration:

- RAM restricted to the qualified 128 MiB window.
- Memory range: 0x48000000 through 0x4fffffff.
- External SD controller MSDC1 enabled.
- Internal eMMC controller MSDC0 disabled.
- SD bus width restricted to one bit.
- Maximum SD frequency restricted to 400 kHz.
- UHS and 1.8 V switching disabled.
- USB disabled for initial diagnostics.
- Automatic boot disabled.
- Watchdog autostart disabled.
- MMC, FAT and EXT4 write support disabled.
- Persistent environment storage disabled.
- Environment save and erase commands disabled.
- EFI loader disabled.
- FAT, MMC, hash and booti commands retained.

The original upstream source tree remains unchanged.
A separate Git worktree is used for the UFI build.

## Reproduction

From the OpenStick-MTK repository root:

    bash scripts/build-ufi-uboot.sh

Build artifacts:

    build/u-boot-ufi/u-boot
    build/u-boot-ufi/u-boot.bin
    build/u-boot-ufi/dts/dt.dtb
    build/u-boot-ufi/SHA256SUMS

## Validation

- AArch64 ELF verified.
- Single reset_cpu symbol verified.
- Correct board device tree verified.
- Device tree appended to binary verified byte-for-byte.
- RAM range verified.
- SD controller alias verified.
- SD bus width and frequency verified.
- SHA256 manifest verified.

Binary size: 461176 bytes.
Device tree size: 11224 bytes.

## Remaining work

- Qualify initial stack and relocation memory.
- Review board-specific initialization.
- Verify SD clock and regulator assumptions.
- Verify U-Boot execution on physical hardware.
- Verify Linux handoff from U-Boot.
- Establish a compatible persistent boot entry.
- Verify autonomous cold boot.

The current binary is an offline diagnostic candidate,
not a validated flash image.

No hardware execution or persistent storage modification
was performed during this build.

## DRAM initialization order audit (2026-12-04)

The original MT6735 non-SPL dram_init() calls
fdtdec_setup_memory_banksize() before reserve_board() has allocated
gd->bd in common/board_f.c. The bank helper dereferences gd->bd.
This is a source-level defect, not an observed hardware crash.

patches/uboot-mt6735-dram-init.patch separates early RAM base/size
detection from the later dram_init_banksize() callback. Board boot
parameters now use gd->ram_base instead of the hardcoded original
SDRAM base. The SPL branch is unchanged. The build script accepts
only this exact tracked diff in the separate local worktree.

Two offline builds passed. AArch64 symbol and disassembly inspection
confirms dram_init branches to fdtdec_setup_mem_size_base and
dram_init_banksize branches to fdtdec_setup_memory_banksize.
Final binary size 461104 bytes; embedded DTB 11224 bytes unchanged.
Current local manifest verifies binary, DTB and config.

The linked image has entry offset zero, BSS start offset 0x6dd58,
BSS end 0x74ef0 and relative initial-stack offset 0x80000 above
BSS start. Early heap is 32 KiB and global data is 464 bytes.
These are static properties, not proof of available physical RAM
or runtime stack usage. Relocation and actual initial entry state
remain unqualified.

SD driver uses PIO, not DMA. The MT6735 clock divisor field is
12 bits in both this U-Boot and the local Linux driver. U-Boot
sets async_fifo=true whereas local Linux sets false; do not
assume timing equivalence. Clock rate discovery, controller
reset and pin/rail state still require qualification.

No hardware execution or persistent storage write occurred.
