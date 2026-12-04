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

## Live LK installation preflight (2026-12-04)

User explicitly authorized hardware work. Existing Linux gadget remains
running; eMMC and its partitions are read-only and unmounted.
Live sysfs identifies lk as mmcblk1p5, start sector 58368, 1024 sectors
(524288 bytes). Two independent direct reads through Linux returned
524288 bytes each, equal to each other and the earlier verified LK
partition SHA256 14808c568848f70dc2c715ee0d13ddef588e4828805f56099ef3e638ed4bb1c7.
Private readbacks are stored in build/uboot-hardware-preflight
(mode-restricted files); no original firmware included in Git.

Original LK header: magic 0x58881688, name lk, payload 290044 bytes,
loadaddr and mode 0xffffffff, extended magic 0x58891689 and header
length 512. Payload SHA256 matches earlier verified 76d8d91b9f0c92463d99bfa09c2adfe57f7925138b11bfa9f395c05cf5a28f50.
The current U-Boot binary is 461152 bytes; with a 512-byte container
it would occupy 461664 bytes, leaving 62624 bytes in the partition.
This is a size calculation, not a bootable or authenticated image.

Two direct first-4096-byte reads of original boot (mmcblk1p7)
match SHA256 15a50c20bce3eb0d8c9d494357d5bfba3b122423508aadaa4b53b5d2dcb257de.
ANDROID! header command line is bootopt=64S3,32N2,32N2.
Original LK entry disassembles as AArch32 ARM branch vectors;
candidate U-Boot is AArch64. Reference preloader loads LK before
ATF/TEE and then reads the Android boot header. Exact stock ATF
entry state and supported alternate boot options remain unproven.
Upstream mkimage LK format has basic 512-byte header; the extended
stock fields and entry/load semantics have not been qualified.
Raw replacement cannot be assumed compatible with the original
32-bit LK entry state. Existing stock chain still has no verified
functional Fastboot or physical UART console.

No hardware execution of U-Boot, reboot, write or persistent
installation performed. Both RAM and LK partition capacity suffice;
the blocking issue is a supported and observable entry into AArch64
U-Boot, plus boot-chain validity. Preserve preloader, LK and TEE.

## AArch64 LK installation experiment (2026-12-04)

Original preloader backup SHA256 matches previously verified data.
Its strings include 64S3, 64N2, 32N2 and bootopt=. Public MT6735
platform_parse_bootopt() parses the separate monitor, LK and kernel
execution-state options. This is evidence for a plausible normal
AArch64 LK entry, not proof of stock ATF behavior.
Reference: https://gitlab.com/mt6735-mainline/bootshim

A separate USB ACM diagnostic build was created in
sources/u-boot-ufi-acm and build/u-boot-ufi-acm-fixed.
The regular UFI candidate and worktree remain unchanged.
Sources: boards/ufi6735w-acm.dts, boards/ufi6735w-acm.env and
patches/uboot-mt6735-optional-usb-regulator.patch. In addition
to the existing DRAM and SD-clock patches, the USB driver
checks its optional VUSB regulator pointer before using it.
The board DT enables USB peripheral mode without generic
supply or pinctrl references; actual rail availability remains
unverified. ACM console selected through compiled default
environment. PIO USB, no autoboot, no persistent environment,
no mass-storage, fastboot or SDP gadget functions. No eMMC
or filesystem write commands enabled in U-Boot.

Build verified: raw binary 491632 bytes; stock mkimage mtk_image
LK container 492144 bytes; 32144 bytes spare in 512 KiB partition.
The candidate uses basic MediaTek LK format and proposed
aligned load address in the tested RAM range. Extended stock
header compatibility and physical load ownership are unproven.

User explicitly authorized installation and accepted device
failure risk. Live Linux verified exact LK partition geometry,
RO state and original LK/boot-sector content against backups.
Only LK partition and first boot sector were written with the
experimental candidate and regular AArch64 LK boot option;
no preloader, ATF, GPT or RF/calibration changes. Both written
regions read back byte-identically twice. All eMMC RO flags
restored after write. Original LK and original boot-sector
backups remain in build/uboot-hardware-preflight, local only.

Normal power/port cycle on the isolated UFI port after clean SD
unmount: preloader Device 92, disconnect, next preloader Device
93 after about 36.1 seconds. No U-Boot ACM device appeared.
This is a failed observable boot test, not proof that the CPU
never entered U-Boot. Prior stock boot loop was about 24 s.

Recovery port cycle accepted by preloader, Device 94, stage2
reported loaded. Subsequent launch of the known Linux diagnostic
environment was blocked before execution. Read-only host check
confirmed 0e8d:2000, Device 94, and no new recovery boot log.
IMPORTANT: experimental LK and boot-sector contents remain
installed; rollback has NOT occurred. Original files verified
on host. No successful normal or autonomous U-Boot boot claimed.
Restore verified originals and reestablish known Linux environment
before any further persistent experiment. Do not retry a blocked
tool action through another route.

AArch32 fallback requires separate port: upstream TARGET_MT6735
selects ARM64, and the platform init uses ARMv8 MMU types and
startup infrastructure. Current Linux kernel is AArch64, so
even a working 32-bit U-Boot would need a supported handoff
to that kernel or a separately built 32-bit kernel.

## Plan B: offline AArch32 port (2026-12-04)

User selected Plan B after the inconclusive AArch64 hardware boot.
No further flash writes or reboot attempted. Read-only host check
still shows MediaTek preloader Device 94 (0e8d:2000). The preceding
AArch64 experiment has NOT been rolled back. Recovery remains the
prerequisite to subsequent hardware tests.

A separate detached source worktree sources/u-boot-ufi-a32 at pinned
revision 3d74bf168618b78567c31b3f4ec96430f3b565c8 and output directory
build/u-boot-ufi-a32 preserve both AArch64 candidates.
Combined patch patches/uboot-ufi-a32-combined.patch applies to clean
upstream, includes reviewed prior DRAM/SD/USB fixes and AArch32 changes.
Do not apply it on top of the individual patches. Target selects CPU_V7A
rather than ARM64 for this worktree only; ARM64-specific MMU structures
and noncached allocator configuration are excluded. Both caches disabled
for diagnostics, CP15 cache API compiled, ARM generic timer disabled in
favor of existing MediaTek timer path. No custom secure monitor or PSCI
implementation enabled. Initial missing hang declaration and competing
timer/cache linker symbols resolved during compilation.

The build uses arm-none-eabi-gcc 14.2.1. Config and DT are stored as
configs/ufi6735w-a32-uboot_defconfig and boards/ufi6735w-a32.dts.
Build with bash scripts/build-ufi-uboot-a32.sh (offline only).
The proposed linked text address and initial stack are compile-time
choices, not qualified hardware loading or ownership. Original stock
LK's expected entry state and actual RAM placement remain unknown.
No image packaging or physical execution of this candidate performed.

Verified ELF32 little-endian ARM EABI5, appended DTB byte-identical,
RAM 128 MiB, SD 400 kHz, eMMC disabled, USB peripheral ACM,
no autoboot, persistent environment, filesystem writes, mass storage,
SDP or fastboot. Final binary 445584 bytes, 78192 bytes margin in
512 KiB LK partition assuming a 512-byte header (size only).
All three manifest checks passed.
The currently working Linux diagnostic kernel is AArch64; an AArch32
U-Boot build does not by itself provide a supported handoff to it.
A separately qualified 32-bit Linux build is an alternative.
No successful AArch32 hardware boot claimed.

## ARM32 Linux and diagnostic userspace (2026-12-04)

Separate offline kernel build uses the unchanged pinned Linux source
a62a3e8f93c1f1d047167c6944339732ffa38f54 and GCC 15.2.0
arm-linux-gnueabihf-. Installed Ubuntu cross compiler and cross libc
development packages on Swimputer. No changes to the earlier ARM64
kernel configuration, source, SD files or running hardware.

A lean allnoconfig-derived configuration enables ARMv7-A, MMU,
EABI, VFP/NEON, one CPU, GIC, architected timer, ELF and initramfs,
MT6735 clock/pinctrl/MMC/PIO MUSB/PHY, MT6328 regulator, PMIC wrapper,
USB ConfigFS ECM/ACM, IPv4, FAT/ext4, modules and OF overlays.
The ARM32 tree uses the generic DT-machine fallback for MT6735.
This is not a hardware validation or complete parity with ARM64.
Initial link failed at mtk_paris_pinctrl_pm_ops; enabling suspend/PM
sleep callbacks resolved the missing symbol. Earlier build rounds
were terminated by explicit time limits; final build returned 0.
Kernel release 7.3.0-rc3-openstick-a32+, ELF32 ARM EABI5.
zImage 2661464 bytes (magic 0x016f2818), raw Image 5639520 bytes.

Device tree derived from the exact verified previous handoff DTB,
retains the qualified 128 MiB memory window and disabled MMC nodes,
removes fixed ARM64 initrd-start/end properties for later bootloader
handoff. ARM32 DTB 13937 bytes. PSCI remains absent. SD overlays and
other experimental kernel modules still need ARM32 recompilation
and runtime qualification.

BusyBox 1.37.0 and Dropbear 2025.89 successfully cross-compiled from
the pinned local archives with static ARM32 EABI5 userspace. Password
and PAM authentication disabled as before; same public lab SSH key
included only in the private local build. Dropbear static glibc
link produced NSS-related warnings, so complete SSH runtime operation
remains unverified. QEMU user-mode Cortex-A53 model unavailable;
Cortex-A15 model ran BusyBox shell/SHA256 successfully and Dropbear
version invocation ran. This is not a full VM or physical kernel boot.
ARM32 initramfs 1570488 bytes, gzip verified.
Five artifact hashes in local build/mt6735-a32-diagnostic/SHA256SUMS.

Reproduction scripts: scripts/build-ufi-linux-a32.sh and
scripts/build-ufi-initramfs-a32.sh (takes existing SSH public key).
Configurations stored in configs/mt6735-a32-diagnostic.config and
configs/busybox-a32.config. The scripts do not access the physical
device; first script requires existing verified handoff DTB, second
the pinned local source archives and qemu-arm. Script syntax checks
passed; component builds and assembly were executed separately.
No ARM32 image has been transferred to the stick. The previous
experimental AArch64 LK and boot-sector contents remain in flash;
known-good recovery/rollback still required before hardware tests.

## ARM32 modules and system-level QEMU smoke test

Re-ran both ARM32 kernel and initramfs build scripts successfully.
Compiled all 11 existing diagnostic modules from unchanged module
sources, separate output build/modules-a32, using matching ARM32
kernel exported symbols. All are ELF32 ARM, vermagic
7.3.0-rc3-openstick-a32+ mod_unload ARMv7 p2v8. No compile errors.
SD/eMMC/PMIC overlays apply offline to copies of board-a32.dtb;
SD-only enables SD with eMMC disabled, eMMC-only enables eMMC with
SD disabled, PMIC overlay enables wrapper with PMIC child disabled.
This checks FDT merging, not hardware behavior.

A system-level test of the actual ARM32 zImage and a copy of the
initramfs with a dedicated test-init ran on QEMU 10.2.1 orangepi-pc
(Cortex-A7). This virtual machine requires four CPU objects and
1 GiB emulated RAM; the kernel is uniprocessor. Custom minimal DT
describes the emulated board, not the physical UFI. No network or
physical USB devices attached. The first boot reached init but
failed with ENOEXEC (-8). BusyBox has a Thumb entry (odd e_entry);
CONFIG_ARM_THUMB was disabled, causing ARM elf_check_arch to reject
the binary. Enabled ARM_THUMB, recompiled, and repeated the test.
Actual observed markers A32_SMOKE_INIT_ENTERED,
A32_SMOKE_BUSYBOX_DROPBEAR_CONFIGFS_OK, A32_SMOKE_COMPLETE.
The test mounts proc/sysfs/devtmpfs/devpts/configfs, checks armv7l,
SHA256 of abc and Dropbear version, then halts. Early console carries
the messages through /dev/kmsg; the ordinary UART console is not
present on this minimal emulated DT. QEMU timeout exit 124 follows
successful halt because poweroff is unavailable; not a kernel panic.
Serial CRLF is normalized for exact marker matching. This is not a
test of original init's USB/SSH services, U-Boot, physical MT6735
peripherals, or 128 MiB RAM capacity.

Updated kernel config and build script require ARM_THUMB and refresh
Module.symvers from the completed kernel link. Rebuilt all 11 modules
against corrected kernel; manifests verified. New kernel zImage
2661640 bytes; raw Image 5639520 bytes; initramfs 1570481 bytes;
board DTB 13937 bytes. Source scripts:
scripts/build-ufi-modules-a32.sh and scripts/test-ufi-linux-a32-qemu.sh.
Both executed successfully. QEMU fixture tools/qemu-a32-smoke.dts.
All results are offline only; original ARM64 files unchanged.
No physical recovery, reboot, flash writes, firmware execution,
or SD update in this step. Previous experimental AArch64 install
still present; blocked recovery/rollback remains the prerequisite.

## 128 MiB constrained virtual Linux boot

Extended the isolated QEMU smoke test with --128m. Orange Pi PC
still requires 1 GiB of emulated RAM, but the fixture DT and kernel
command line restrict Linux to 128 MiB. Default QEMU initrd placement
at 0x48000000 is outside that window, so the first test failed with
initrd disabled and no root filesystem. The corrected virtual fixture
loads the test initrd within the emulated 128 MiB region and sets its
DT properties; the physical UFI DT and kernel are unchanged.

Observed Memory: 121976K/131072K available and all three existing
smoke markers, with no kernel panic. This confirms the kernel and
test userspace execute within the constrained memory budget. It does
not exercise U-Boot, MT6735-specific peripheral operation, or the
original USB/SSH startup path. Run:
bash scripts/test-ufi-linux-a32-qemu.sh --128m

A new search for a board-specific official recovery package found
no verifiable HiLAN UFI6735W V1.1 package. Physical USB enumeration
remains 0e8d:2000. Earlier recovery remains blocked; no physical
changes or rollback performed in this step.

## Separate ARM32 conventional SD boot preparation

Added scripts/prepare-openstick-a32.sh, a host-only preparation script
for an independently working ARM32 U-Boot. It verifies both build
manifests, stages separate A32/ZIMAGE, A32/INITRD.GZ, A32/BOARD.DTB
and creates a conventional ARM Linux BOOT.SCR with stock mkimage.
The script includes bounded FAT file reads, length and SHA256 checks,
and bootz only after all checks pass. Requires explicit runtime
layout confirmation and prequalified load addresses and SD partition.
No physical load layout is asserted or generated here.
The separate staging bundle is checked via SHA256SUMS and the
script container header CRC, payload CRC and exact source text.

Enabled HUSH_PARSER and HASH_VERIFY in ARM32 U-Boot defconfig;
successful rebuild, 456848 bytes, 66928 bytes remaining in LK
assuming 512-byte header. Autoboot and filesystem write commands
remain disabled. Existing ARM64 recovery wrapper unchanged.
The new script is NOT a replacement for the blocked preloader
recovery launch, does not communicate with the stick, does not copy
anything to SD, and has not been executed inside a physical U-Boot.
Generated bundle build/sd-staging-a32/bundle.S19DIwNI verified.
Host-side preparation is complete; independent runtime qualification
and recovery of the original flash contents remain outstanding.
