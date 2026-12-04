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

## SD clock-limit audit and correction (2026-12-04)

The pinned MMC driver used to replace an explicit f_max below f_min
with the full source-clock rate. It also truncated unsigned-long
clock-provider error returns into a u32. The offline UFI candidate
now includes patches/uboot-mt6735-sd-clock-limit.patch: reject error,
zero and out-of-range clock rates, round divider-limited minimum
frequency upward, clamp a missing or excessive maximum to the source
rate and reject an impossible explicit maximum. Clock probe must not
silently raise the configured 400 kHz limit.

The initial use of DIV_ROUND_UP_ULL failed to compile because do_div
was undeclared; replaced with division plus nonzero remainder.
scripts/test-ufi-uboot-sd-clock.py compiles the exact modified
validation block in a host harness; 11 cases pass, including errors,
zero, limit conflict, 8/12-bit divisors and rounding boundary.
Two subsequent ARM64 offline builds and manifest checks passed.
Binary 461152 bytes, DTB 11224 bytes unchanged.
The build script verifies both exact patches in the detached worktree.

Static startup review: position-independent U-Boot requires a 4 KiB
aligned load address. Current linked BSS begins at offset 0x6dd88,
ends at 0x74f20; initial SP offset is (0x6dd88 + 0x80000) rounded
down to 16 bytes, or 0xedd80. Early malloc takes 32 KiB and global
data 464 bytes, giving initial C stack top offset 0xe5bb0.
Actual stack depth and physical placement remain unqualified.
Relocation is top-down from the DT-derived RAM top, nominally
0x50000000, with MMU tables, monitor, 8 MiB heap, noncached area,
board/global data, FDT and stack reservations. The inherited MMU map
still covers substantially more than physical RAM; mapping is not
proof of physical ownership. No hardware addresses allocated or
tested as part of this audit.

The native U-Boot driver is PIO; runtime clock discovery,
controller initialization, source-clock accuracy and asynchronous
FIFO difference remain unqualified. The inherited clock-provider
probe writes PLL timing registers; do not assume probe is read-only.
No physical UART console confirmed. USB disabled in the candidate.
Next qualify observable startup and RAM bounds before hardware
execution; no persistent boot image packaging or flash attempted.

## RAM capacity conclusion (2026-12-04)

Live Linux /proc/iomem confirms System RAM 0x48000000..0x4fffffff,
128 MiB. MemTotal 109728 KiB and MemAvailable 55656 KiB in the
current running Linux are not the pre-OS bootloader RAM budget.
Physical UART adapter is not present on Swimputer; ttyACM0 is the
existing Linux gadget, not a U-Boot console.

The offline UFI MMU normal-memory map is now limited to the exact
128 MiB DT range, rather than the inherited 3 GiB generic map.
The inherited MMIO window is unchanged. The updated combined
DRAM patch applies to clean pinned reference source.
For a separate worktree with an older revision of the patch,
the exact-diff guard may reject the build; do not overwrite local
changes. A fresh detached worktree at the pinned revision is the
reference for reproduction.

scripts/check-ufi-uboot-ram.py reads current ELF symbols, generated
configuration/structure sizes, DT and Linux ARM64 Image header.
It models the reviewed page-table count and top-down reservations
with an explicit 1 MiB runtime stack allowance. It does not allocate
memory, communicate with hardware, or prove runtime stack usage.

Result: raw U-Boot 461152 bytes, monitor+BSS 479008 bytes,
page table estimate 32768 bytes, modeled top reservations including
stack 13643344 bytes (13.011 MiB), below 16 MiB budget.
Linux Image runtime footprint 20054016 bytes, initrd 1802142 bytes,
DTB 14016 bytes. With additional 2 MiB boot staging allowance,
aggregate budget leaves 93473186 bytes (89.143 MiB) unassigned.
These totals are not a validated physical loading layout.
No RAM capacity blocker. Remaining issues are a supported
persistent boot entry, physical console/observable execution,
and hardware initialization. No hardware run or flash write.
