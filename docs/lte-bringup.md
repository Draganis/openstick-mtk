# MD1 LTE bring-up (2026-12-04)

## Scope and first hardware survey

WiFi deferred at commit 2e5d298. Existing diagnostic Linux gadget at physical USB port 1-2.3.2, Device091, no reboot this session. Swimputer hostname resolution at jumphost still pointed to its former address; Home Assistant active IP and network checks identified current address. SSH via configured jumphost and existing swimputer identity with strict host-key checking and HostKeyAlias=swimputer succeeded. No DNS, DHCP, routing or host key configuration changed. Lab SSH to stick retained independent pinned boot key and physical USB path guard.

Live AP-side reads (two identical passes, build/lte-firmware/live-md-ap-state.log): MD1 remap registers 0x10000300/304/308/30c all zero; INFRA_MISC 0x10000338=0x14 (MD1 source clock field already 1), SPM MD1_PWR_CON 0x10006284=0xd, both power status words 0x0080a2ff (MD1 bit0 set), INFRA gate status0, EMI MPU violation status and target0. Confirms AP-visible MD1 domain-on indication, not running firmware or powered/qualified RF. No modem-bank MMIO touched or MD boot command issued.

Pinned MT6735M vendor files already include ccci_platform.c, cldma_platform.c, modem_reg_base.h, CLDMA registers and DTS. Added five CCCI utility source/header references with Git blob IDs and SHA256 verified against pinned revision fd56f2dfa7b44175599189a56b057a51cfebcc1d (manifest). Original and reference hardware compatibility not established by this source alone. Mainline lacks matching ECCCI/CCMNI. No modem firmware loaded.

## Original modem and DSP extraction

Existing eMMC overlay activated on known board, original PMIC rail preflight passed. Samsung N9XRMB, 3670016 sectors, all user-area block nodes and boot0/1 set read-only, RPMB untouched. System partition p20 start LBA360448 length1228800. Mounted ext4 read-only with noload, no journal replay, no repair. FIEMAP verified single contiguous extents:

| Original file | Bytes | Physical offset within system partition | Extent length |
|---|---:|---:|---:|
| modem_1_lwg_n.img | 9617524 | 586137600 | 9621504 |
| modem_1_ltg_n.img | 8642748 | 577490944 | 8646656 |
| dsp_1_lwg_n.bin | 1411752 | 576077824 | 1413120 |
| dsp_1_ltg_n.bin | 1411752 | 574664704 | 1413120 |

Original copies stored locally in build/lte-firmware/pass1..6 (private parent directory), six LWG modem full reads, two LTG modem reads, four per DSP variant, with cache eviction between passes. Known marker 0xdeadadde at sector start recurs. New strictly read-only ARM64 tools/read-modem-sectors.c performs O_DIRECT pread of the verified LWG modem or LWG DSP extent, 16 samples per strictly increasing file-sector index. No arbitrary physical offset option. Guard exact card size/BLKROGET/GPT signature, host separately verifies card identity, partition geometry, exact FIEMAP, unmounted eMMC and transferred program hash. Use only after verifying these unchanged on this board. No data writes. Four targeted LWG modem batches, 1001 sector indices including repeats across batches, 16016 sector reads; one DSP batch, 150 indices, 2400 reads.

Old local system-reconstructed-unverified.bin and system-verified-20261129.bin compared at the exact live extent: 15123 and 16579 non-marker conflicts respectively against current marker-free known sectors; these dumps are NOT reliable donor data, even when missing-sector candidates contain no marker. No substitution or cross-variant mixing.

Offline scripts/analyze-lte-readbacks.py checks expected lengths, exact targeted-batch sizes and indices, marker rejection and all non-marker sample equality per sector, demands at least two agreeing reads. Incomplete/conflicting images produce no executable candidate or zero-filled reconstruction. A complete consensus would still be repeatability evidence, not an authentic vendor hash. Host selftest verifies complete reconstruction in memory and rejects single/missing/conflicting sectors. Actual report build/lte-firmware/analysis.json:

| Image | Confirmed >=2 | Single | Missing | Conflicting |
|---|---:|---:|---:|---:|
| LWG modem | 18626 | 24 | 135 | 0 |
| LTG modem | 9367 | 580 | 6934 | 0 |
| LWG DSP | 2669 | 29 | 60 | 0 |
| LTG DSP | 2516 | 82 | 160 | 0 |

No complete image qualified. Local targeted lists, raw samples, original proprietary binaries and analysis outputs excluded from git. Further public firmware search by board/model and exact build timestamp found no verified exact match; do not use unrelated phone firmware simply because the SoC ID matches.

## Footer and prospective memory layout

Both modem files have matching last 284-byte packed CHECK_HEADER v3 footer across at least two full reads. Pinned mt_ccci_common.h defines fields; ccci_util_lib_load_img.c checks platform, MD system, requested RAM and DSP bounds. LWG type5, release product2, MD system1, MT6735_S00, build 2017/10/23 03:26, memory 0x3000000 (48MiB), md_img_size0x92be74 (9617012). LTG type6, same platform/system/release, build 2017/10/23 03:28, memory0x2b00000 (43MiB), md_img_size0x83debc (8642236). Both md_img_size values are 512 bytes smaller than file length, not assumed equal to raw file size; vendor loader permits image size at least reported size. Both DSP offset0xa20000, region size0x219d1c (2202908) within MD RAM, 64KiB aligned. Separate matching DSP files located by vendor name and extracted above, smaller than declared region. Firmware header validity is not proof of body integrity, authenticity, board or RF compatibility.

Vendor MT6735M DTS reserve size0x3810000 (56MiB +64KiB), alignment32MiB, md_smem_size0x10000. Vendor CCCI utility calculates MD region size as aligned total minus SMEM (56MiB), SMEM follows. An OFFLINE candidate arrangement at 0x44000000 would put MD image/RW [0x44000000,0x47800000), DSP start0x44a20000, SMEM [0x47800000,0x47810000). It ends below Linux RAM start0x48000000. This is arithmetic only: lower 128MiB was intentionally excluded from current Linux DT; complete physical extent, boot scratch, secure firmware and DMA ownership are NOT established. No mapping or allocation created, no candidate DRAM writes, no EMI MPU configuration. Before any MD release, qualify actual reserved memory, explicit deny protection for AP/kernel RAM, exact remaps and power/reset sequencing, then implement ECCCI/CCIF/CLDMA runtime handshake and RF-safe board-specific initialization. Do not copy unrestricted vendor remap over all banks blindly.

## Next step and reproducibility

Read-only AP survey: transfer scripts/read-live-md-state.sh via verified SSH and execute with sh on exact board; existing two live passes used same commands. Re-run offline analysis with python3 scripts/analyze-lte-readbacks.py (default build/lte-firmware); --selftest does not read hardware. Reproduce target samples only with verified fresh FIEMAP/card and unmounted read-only eMMC; build with aarch64-linux-gnu-gcc -static -O2 -Wall -Wextra -Werror tools/read-modem-sectors.c. Input indices are relative to exact original file extent; argument lwg-dsp selects only the verified DSP extent. Each 512-byte output record is one direct read, 16 per index. Preserve raw evidence locally; do not distribute firmware or raw dumps.

Remaining blockers are complete original firmware/DSP integrity, physical reserved memory ownership, board-specific VLTE/clock requirements and native ECCCI transport. Prefer qualifying non-executing memory/transport prerequisites and recover exact missing sectors or matching vendor image; do not execute corrupt partial binaries. Autonomous SD boot can proceed independently if firmware recovery remains blocked. Existing SD patch bundle unchanged. eMMC overlay remains loaded, all data nodes RO, original system unmounted.
