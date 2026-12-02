# Radio bring-up: first live hardware survey (2026-12-02)

## Scope
Device 057, clean PIO Linux #4, physical USB ECM and pinned SSH. Existing SD mounted read-only. Initially only lo/usb0, no SDIO devices or modem interface. Mainline lacks the matching legacy CONSYS/WMT/WLAN and ECCCI/CCMNI implementation; t7xx is a different PCIe modem family, not a drop-in driver. No foreign firmware started, no radio transmission requested, no flash writes.

## Verified source references
Fetched 16 exact platform source files from pinned OrangePi4G-iot_kernel revision fd56f2dfa7b44175599189a56b057a51cfebcc1d; all Git blob IDs and SHA256 hashes checked. Reproduce with python3 scripts/fetch-radio-platform-reference.py. Manifest manifests/radio-platform-reference.json. Both legacy vendor DTS variants, CONSYS hardware header and platform code, ECCCI MT6735 glue and CLDMA register headers. These are reference-board descriptions, not evidence of UFI wiring/calibration.

| Resource | MT6735M vendor DTS / code |
|---|---|
| CONSYS MCU config | 0x18070000, ID offset 0x8 (accepted IDs 0x321/0x335/0x337) |
| WLAN host interface | 0x180f0000, GIC SPI 226 |
| CONSYS interrupts | GIC SPI 227 BGF, 225 WDT |
| AP CLDMA always-on | 0x1000a000 |
| MD CLDMA always-on | 0x1000b000 |
| AP / MD CLDMA PDN | 0x1021a000 / 0x1021b000 |
| AP / MD CCIF | 0x1020a000 / 0x1020b000 |
| MD interrupts | SPI 145 CLDMA, 140 CCIF, 221 watchdog |
| Vendor modem reservation | 0x3810000 (56.0625 MiB), aligned 32 MiB |
| Vendor CONSYS reservation | 0x100000 (1 MiB), aligned 2 MiB |

Mainline has the MT6735 CONN and MD1 genpd domains and infracfg clocks connmcu_bus, cldma, ccif0ap, ccif1ap, plus MT6735M pwrap and MT6328 regulator drivers. These are useful prerequisites, not radio protocol drivers. Current 128 MiB Linux RAM window intentionally excludes lower RAM; do not map the vendor's high physical addresses or allocate radio shared memory until physical ranges and ownership validated. Do not copy reference WMT_SOC.cfg co_clock_flag=1 to the UFI without confirming its oscillator topology. Native AArch32 and ARMHF linker dependency test succeeded (docs/armhf-runtime.md), not actual WMT loading.

## AP-side live status
Only known AP always-on registers read with BusyBox devmem, repeated identical values. Script scripts/read-live-radio-state.sh, run via pinned SSH. No radio MMIO reads because supplies not qualified.

| Address | Value | Interpretation per matching vendor/mainline sources |
|---|---|---|
| 0x10006280 | 0x0000000d | CONN power ctrl, on/on_s and reset release set, ISO/clock-disable clear |
| 0x10006284 | 0x0000000d | MD1 power ctrl, same bits |
| 0x1000660c | 0x0080a2ff | SPM primary status, bits 0 and 1 set |
| 0x10006610 | 0x0080a2ff | SPM secondary status, bits 0 and 1 set |
| 0x10000220 | 0 | AXI protection enable |
| 0x10000228 | 0xe08608a0 | Both CONN mask 0x104 and MD1 mask 0x1f000000 clear |
| 0x10212018 | 0x00008000 | Vendor CONSYS reset bit12 clear |
| 0x10000048 | 0 | INFRA gate status, CONN MCU/CLDMA/CCIF gate bits clear |

CONN and MD1 power domains report on, not evidence of powered RF rails, running MCU firmware, or working modem. Mainline genpd initialization could have established this state; no pre-Linux comparison. AP registers match across reads. Logs build/radio-bringup/live-{power-status,bus-status,clock-wrap,ap-repeat}.log.

## MT6328 PMIC read-only transaction survey
The live DT pwrap node remains disabled, wrapper initialized by previous boot stage, no platform driver bound. WACS2 enable/init and wrapper enable all 1. Read via WACS2 16-bit transaction, verified matching MT6735M offset mapping in drivers/soc/mediatek/mtk-pmic-wrap.c, only AP wrapper read command and result acknowledgment written. Bit31 is always zero in read command. No writes to PMIC registers. Require idle/sync/init before command, bounded polling and clear WACS2 result-valid. The first run's idle/sync guard aborted before any read result; after waiting for both FSM idle and sync idle, all ten registers read in two identical passes. Script scripts/read-live-radio-pmic.sh must not run concurrently with a live pwrap driver or other AP WACS2 user.

| Register | Value | Interpretation |
|---|---|---|
| HWCID 0x0200 | 0x2830 | MT6328 family ID 0x28 |
| SWCID 0x0202 | 0x2820 | software ID |
| VCN28_CON0 0x0a0e | 0x0100 | enable bit1 clear, hardware enable status bit15 clear |
| VCN33_CON0 0x0a10 | 0x0100 | shared VCN33 hardware enable status bit15 clear |
| VCN33_WIFI_CON1 0x0a12 | 0x0000 | enable bit1 clear |
| VCN33_BT_CON2 0x0a14 | 0x0000 | enable bit1 clear |
| VCN18_CON0 0x0a3a | 0x0100 | enable bit1 clear, hardware enable status bit15 clear |
| ADLDO_ANA_CON6 0x0a5a | 0x8000 | raw selector register |
| VMCH_CON0 0x0a1c | 0xc102 | enable bit1 set, matches prior SD probe |
| VMC_CON0 0x0a20 | 0xc102 | enable bit1 set, matches prior SD probe |

Enable/status masks from drivers/regulator/mt6328-regulator.c. These are register states, not measured voltages. VCN18/VCN28/VCN33 are not enabled in these reads; do not read 0x18070008 or start radio firmware yet. Next qualify safe MT6328 regulator integration using mainline pwrap/MFD and explicit constraints to preserve boot-critical rails, confirm board-specific co-clock configuration, then verify controlled CONSYS power/reset/clock sequence and ID. Vendor power sequence includes VCN18 1.8V, VCN28 conditional on co-clock, separate VCN33_WIFI 3.3V, CONSYS reset, MTCMOS/clock/EMI setup. Do not bulk-enable PMIC nodes or copy phone regulator constraints blindly; SD currently powered through preloader and must remain stable. LTE later needs original verified modem image, CCCI shared memory and calibration/NVRAM compatibility; no modem MMIO/DMA writes performed. Logs build/radio-bringup/live-pmic.log. USB configured, SSH and SD read-only remained operational after survey.

## Live native pwrap binding and bounded regulator tests (2026-12-02)

Same physical Device 057 and clean PIO kernel, no reboot. At start uptime ~48 minutes, SSH and read-only SD intact. Reviewed native pwrap, MT6397 MFD and MT6328 regulator sources. Full PMIC child binding would require an unverified external PMIC IRQ and register all supplies; existing phone DT constraints not safe to copy. Instead modules/lab-pmic-wrapper enables only the existing MT6735M pwrap node, introduces disabled MT6328 child for slave matching, checks wrapper enable/init and idle before overlay. Native driver skips initial full bus reset when INIT_DONE2=1; it does configure AP-side DCM, timer, watchdog and IRQ normally. Bound mt-pmic-pwrap and IRQ 244 (hwirq 163). One unexpected interrupt int=0x1 on initial binding, count remained 1 after tests, Err=0. No claim of external PMIC IRQ support. Wrapper module deliberately not unloadable; do not unbind while live. Raw WACS2 script must not be used now (disabled-node guard rejects it).

Extended pinned vendor manifest with upmu_hw.h and pmic.h, 18 files total. Verified VCN18 enable bit1, SW/HW ON_CTRL bit3, QI enable bit15; VCN33 WIFI enable bit1 at CON1, hardware enable bit15 at shared CON0, shared voltage selector mask 0x70 at ADLDO_ANA_CON6. Corrected earlier status-bit interpretation (bit15 rather than bit0, which is mode-related). Selector value 0 corresponds to 3.3V in mainline driver table. Still no confirmation of board oscillator/co-clock topology.

Built narrow out-of-tree lab_vcn18 adapter against exact clean PIO kernel using native pwrap regmap and regulator_register plus standard regulator_enable_regmap/disable_regmap. Only VCN18 registered, fixed 1800000 uV, change-status allowed. No bulk MFD/regulator activation. Read-only registration (pulse=0) compared 16 registers before/after, all exact. Then removed only that adapter and reloaded with pulse=1: ~20ms delay before read, PMIC 0x0a3a 0x0100 -> 0xc102 (enable and QI bit set) -> 0x0100 after disable. All 16 before/after matched. Sysfs instance number changed from regulator.2 to regulator.3 on re-register; initial post-test lookup of fixed number failed, repeated lookup by name confirmed disabled, status off, microvolts 1800000, num_users 0. No physical voltage measurement. One initial compile failed for missing of_platform.h, corrected before loading.

Built separate lab_vcn33_wifi adapter. Loading this module is an explicit bounded hardware pulse test, not read-only. Exact precondition: radio regs off, selector 0x8000, PMIC IDs and SD regs as before. Registers only WIFI supply, fixed 3300000 uV based on existing selector; no selector writes. Enables VCN18 through prior adapter, checks enable/QI, then VCN33 WIFI using regulator core, reads 16 registers, disables WIFI then VCN18, verifies all restored. On-state VCN18 0xc102, shared VCN33 0xc100, WIFI CON1 0x0002, BT CON2 0x0000, VCN28 0x0100, selector 0x8000. All other 13 on-state comparisons and all 16 final comparisons exact. Both named regulator sysfs devices disabled, zero consumers. VCN18/VCN33 pulses demonstrate controllable PMIC rails, not RF operation or measured voltage. VCN28 intentionally untouched until oscillator topology clarified. No radio MMIO, CONSYS reset/firmware, or modem execution; no persistent writes. Original SD manifest and PIO.SHA all five file hashes matched again after both pulse tests; USB configured and SSH active. Modules remain resident (both rails off). Out-of-tree taint and OF property-leak warning remain; no production driver claim. Native pwrap integration achieved; full unmodified MT6328 MFD/regulator driver remains deferred, lab adapters use its verified register definitions and Linux core helpers. Build script scripts/build-lab-radio-regulators.sh; logs build/{lab-pmic-wrapper/live-probe,lab-vcn18/read-only,lab-vcn18/pulse,lab-vcn18/post-pulse-verification,lab-vcn33-wifi/pulse,lab-vcn33-wifi/post-pulse}.log. Next qualify oscillator and VCN28 requirement, then guarded CONSYS ID read and memory mapping before WMT firmware. Do not copy reference WMT config blindly.
