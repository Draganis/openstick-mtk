# USB diagnostic build

2026-12-01: Separate ARM64 configuration derived from existing mainline board build. Linux revision a62a3e8f93c1f1d047167c6944339732ffa38f54.

Verified Kconfig selections: USB_MUSB_MEDIATEK, USB_MUSB_GADGET, USB_MUSB_HDRC, NOP_USB_XCEIV, USB_GADGET, USB_CONFIGFS, USB_CONFIGFS_ECM, USB_CONFIGFS_ACM, PHY_MTK_TPHY, CONFIGFS_FS, UNIX98_PTYS are built in (=y).

Build from repository root:

```sh
mkdir -p build/usb-kernel
cp configs/usb-arm64.config build/usb-kernel/.config
make -C sources/linux O="$PWD/build/usb-kernel" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- olddefconfig
make -C sources/linux O="$PWD/build/usb-kernel" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j4 Image
```

This configuration is not a hardware-validated image. Board-specific device tree, initramfs gadget setup and SSH authentication remain to be tested. No flash writes performed.

## Build and virtualization cleanup

The original USB kernel compiled successfully (exit 0, 2026-12-01 12:13 CET). ARM64 Image approximately 41 MiB; SHA256 7f57cea277070aee20e1dd3c36537ebcb756483c3f8ba23ad841ee35d5d06fed. Not tested on the physical board.

The ARM64 defconfig inherited unnecessary KVM, Xen, paravirtualization, VirtIO and Vhost options. These originate in configuration, not the build host. A separate USB-only baseline is stored in configs/usb-lean-arm64.config, with a readable delta in configs/usb-lean.diffconfig. REMOTEPROC selects VirtIO and is disabled for this diagnostic variant only; reconsider it for future modem work. MMC_SDHCI_XENON is a Marvell controller, not Xen virtualization, and is also unnecessary here. After olddefconfig no enabled virtualization-related symbols remain in the checked set. MediaTek USB, ECM, ACM, PHY, MMC_MTK, initramfs, networking and PTYs remain built in. Original USB and QEMU configs are unchanged.

Build using build/usb-lean-kernel as O= directory and the new config. Size comparison and physical board tests pending. No device writes.

## MediaTek-only diagnostic profile

2026-12-01: configs/mt6735-diagnostic.config derives from usb-lean-arm64.config. All other ARM64 platform selections from arch/arm64/Kconfig.platforms disabled. Disable ACPI, EFI, NUMA, hibernation, kexec, crash dump, PCI, display, sound, multimedia, USB host controllers, USB storage and ATA/SCSI/UFS. Optimize for size (-Os). Keep MT6735 pinctrl, PMIC wrapper, UART, MediaTek USB peripheral controller/PHY, ECM and ACM, MMC_MTK, networking and initramfs. This is a MediaTek-family diagnostic configuration, not yet a complete board port. Future radio work may require additional options. The previous builds remain separate. No hardware writes or hardware validation.

Lean build completed 2026-12-01 13:40 CET, exit 0. Uncompressed ARM64 Image: 41419264 bytes versus 42785280 bytes for original USB profile (3.19% smaller). SHA256: fcc2634e6ccd968077810e67eb02e0114351e802d9fd1fd134c9cda0d179dd70. Hardware boot remains untested. Next build: MediaTek-only diagnostic profile.

MediaTek-only build completed 2026-12-01 14:22 CET, exit 0. ARM64 Image 19400712 bytes (54.66% smaller than original USB image). SHA256 260fcc1836aab4189242b6f48685b05b6079807fd4a2f667a756ba8cc602b09d. Deterministic gzip (-n -9): 7712355 bytes, SHA256 3ee54290a935566004462c4e045ba2ed9b9668122f6a99b23a409119f9a0a2be, gzip integrity test passed. Existing minimal initramfs 1209395 bytes. Combined payload is below the 16 MiB boot partition capacity, but boot image packaging, bootloader decompression support, board DT and USB initialization remain unverified. No hardware boot or flash writes.

## Clock and regulator correction

2026-12-01: audit of compiled objects found COMMON_CLK_MT6735 disabled. The board also needs the MT6328 regulator driver, which was disabled despite the generic PMIC wrapper being enabled. Enable COMMON_CLK_MT6735=y and REGULATOR_MT6328=y. Verified both after olddefconfig, together with the existing USB gadget and pinctrl selections. Display/GPU-specific clock drivers remain off. Previous uncompressed Image preserved as build/mt6735-diagnostic/Image.before-clock; incremental rebuild started with log build/mt6735-diagnostic-clock-build.log. Build completion, board DT, USB initialization and hardware boot not yet verified. No flash writes.

Clock/regulator incremental build completed successfully (exit 0). Required clock and regulator objects are present. Recompressed the resulting Image and verified the decompressed bytes against the new Image. The earlier hashes apply only to the earlier build.

## Experimental board description

boards/ufi6735w-v1.1-diagnostic.dts inherits the MT6735M SoC description. Enables USB peripheral mode and UART0; secondary CPUs disabled. Candidate RAM range 0x40000000 + 256 MiB is inferred, not a verified usable memory map. PMIC wrapper and eMMC disabled in the DT pending board-level verification; regulator driver compiled but not exercised. SoC reserved memory entries inherited unchanged and require review. No board GPIO assignments invented. Build using cpp -nostdinc -undef -D__DTS__ -x assembler-with-cpp -I sources/linux/include -I sources/linux/arch/arm64/boot/dts/mediatek boards/ufi6735w-v1.1-diagnostic.dts followed by dtc -I dts -O dtb. DTC generated 14016-byte blob; two inherited warnings (GIC unit address and DSI address cells). fdtget confirms USB peripheral mode and candidate memory range. This is compile validation only, not a hardware-ready boot image. Do not flash this draft. No physical device writes.

## USB initramfs and SSH userspace (2026-12-01)

Dropbear 2025.89 source fetched from upstream, pinned locally by SHA256 0d1f7ca711cfc336dc8a85e672cab9cfd8223a02fe2da0a4a7aeb58c9e113634 (no independent signature verification). First cross build failed due to missing crypt(); corrected by disabling password and PAM authentication in localoptions.h. Static ARM64 multi-call binary (dropbear, dbclient, dropbearkey) built successfully. glibc static NSS warnings were emitted, but the minimal passwd/group/nsswitch configuration works in the guest.

Reproduce from repository root (requires previously built BusyBox rootfs and ARM64 compiler):

```sh
scripts/build-dropbear-arm64.sh
scripts/build-usb-initramfs.sh /path/to/ed25519.pub
scripts/test-usb-userspace.sh
```

The local build used a dedicated ED25519 development key; private key stays outside the repository and image. Host key generated in RAM at boot, public fingerprint printed to console; verify it before connecting. Password authentication is compiled out, SSH forwarding disabled, listener bound to 10.77.0.2:22. No default gateway, no routing or radio startup. ACM function is configured but no unauthenticated shell attached to it; physical UART/boot console is a local recovery shell. Gadget uses example Linux composite USB IDs and local MAC addresses for one lab device, not allocated production IDs. USB power declaration is a provisional value, actual consumption not measured.

Final compressed USB initramfs: 1802142 bytes, SHA256 011893c884e6a4144473ea3aa7265b5f620c83df9538f04cb146aff49ffc4f96 (local build, includes local authorized public key; not committed). QEMU 256 MiB loopback SSH test passed twice, including actual command execution on aarch64 and rejection of an unauthorized key with explicit authentication failure. No physical USB or board boot tested.

Separate QEMU dummy-HCD config added in configs/qemu-usb-arm64.config. Build started in build/qemu-usb-kernel, log build/qemu-usb-kernel-build.log. After completion, scripts/test-usb-gadget.sh checks ECM and ACM enumeration and gadget IP inside a guest. Test is prepared but not yet run; this does not test MediaTek hardware or external network packet transfer. No flash writes.

### Virtual USB enumeration test completed

2026-12-01: QEMU dummy-HCD kernel build completed with exit 0. ARM64 Image: 5314568 bytes, SHA256 dce1f984614150cf97aa8f5925530794517fb23fe3386d9ec92be6147567eef1. Ran scripts/test-usb-gadget.sh successfully (exit 0). ConfigFS created the composite ECM/ACM device on dummy_udc.0. The virtual host bound cdc_ether to usb1 and cdc_acm to ttyACM0. Both network links were UP/LOWER_UP; gadget usb0 had 10.77.0.2/30. Both /dev/ttyGS0 and /dev/ttyACM0 existed. Guest emitted OPENSTICK_USB_ENUMERATION_OK and powered down. This validates enumeration and interface setup only. No actual serial payload transfer, isolated USB Ethernet packet transfer, physical MediaTek USB, bootloader or board boot validated. No flash writes.

### Bidirectional serial payload and isolated network test preparation

2026-12-01: Extended scripts/test-usb-gadget.sh to open both virtual ACM endpoints in raw mode and compare known payloads in both directions. 14 bytes host-to-gadget and 16 bytes gadget-to-host matched exactly. Repeated successfully after adding optional network test; OPENSTICK_USB_SERIAL_BIDIRECTIONAL_OK observed. This is a QEMU dummy-HCD test, not a physical UFI test.

For Ethernet testing, the original QEMU USB config lacks NAMESPACES and NET_NS. New configs/qemu-usb-netns-arm64.config enables NAMESPACES, NET_NS and PACKET in a separate test-only kernel. Build directory build/qemu-usb-netns-kernel, log build/qemu-usb-netns-kernel-build.log. Build started, completion pending. Once built, scripts/test-usb-gadget.sh --network moves the virtual host ECM interface into another network namespace, assigns 10.77.0.1/30, checks bidirectional ICMP, executes an SSH command through the USB link with guest-only test credentials, and verifies gadget TX/RX counters increase. Namespace isolation prevents a local routing shortcut. The optional network path is prepared and syntax-checked but not yet executed. Physical MediaTek USB, bootloader and hardware Linux boot remain unverified. No flash writes.

### Isolated USB Ethernet and SSH test passed

2026-12-01: QEMU network namespace kernel built with exit 0. First network test received one ICMP reply, then stalled during the multi-packet ping and hit the outer timeout; cause unresolved. Changed to individually bounded single-packet pings. Rerun passed both directions (21.245 ms and 5.776 ms), ED25519 SSH authentication from 10.77.0.1 to 10.77.0.2 and remote command execution (aarch64). Gadget packet counters increased TX 2 to 25, RX 4 to 30. OPENSTICK_USB_SSH_COMMAND_OK and OPENSTICK_USB_ETHERNET_OK observed; guest powered down normally. This validates emulated USB data flow, not physical MediaTek hardware or sustained throughput. No flash writes.

## Offline Android boot image candidate (2026-12-01)

Original boot partition header is readable (payload dump integrity is not established). Legacy ANDROID! header, 2048-byte pages, kernel address 0x40008000, ramdisk 0x44000000, tags 0x4e000000, no second stage or separate DT. Original command line bootopt=64S3,32N2,32N2 indicates AArch32 kernel entry. Reference: https://gitlab.com/mt6735-mainline/bootshim, checked out locally at 169b57cdf2ccbbe79dbca290b8ff789d0ca4e9b9. That project documents MT6735-family devices whose LK cannot switch to AArch64 even with changed bootopt. Whether this applies to UFI is unknown. The upstream shim itself does not decompress Linux. Do not assume it solves the boot problem.

Run python3 scripts/build-diagnostic-boot.py to assemble an OFFLINE experimental legacy image from the existing artifacts. It uses gzip Image plus appended FDT, gzip newc initramfs, legacy SHA1 boot ID, 2048-byte alignment and bootopt=64S3,32N2,64N2. ARM64 header text_offset=0, image_size=0x1320000, flags=0xa; proposed aligned load address 0x40000000 differs from original. Candidate kernel, ramdisk and tags ranges checked for overlap with each other and known SoC ATF reservation 0x43000000..0x43030000, but the actual memory map, LK decompression staging and additional firmware reservations are not known. LK must support gzip decompression, ARM64 switching and appended FDT handoff; none proven. The proposed address may also be rejected or overridden by LK. Do not flash this draft.

Result: build/boot-candidate/boot-experimental-not-flash-ready.img, 9537536 bytes, SHA256 70ef8e141c876b445829ce202b4a765592fa8db6f7d46bbb9b41bf634f430b83 (local build includes local authorized public key; not committed). Round-trip parser verifies header, decompressed kernel, appended DTB and initramfs bytes; file identifies Android bootimg. manifest.json records component sizes and proposed RAM ranges. Boot partition 16777216 bytes; candidate fits in size only. No bootloader execution or physical board validation. The earlier unreliable eMMC reads and Stage2 eMMC timeout remain unresolved. No device writes performed.

## Physical Stage2 RAM transfer diagnostics (2026-12-01)

The actual UFI remains attached on bus 1, port path 2.3.2, VID:PID 0e8d:0003. The previously loaded Stage2 session still responds. Two 256-byte reads at 0x201000 (Stage2 SRAM) and two at 0x44000000 (candidate DRAM) matched respectively. Candidate DRAM initially read as zero; repeated zeros alone are not evidence of working DRAM.

scripts/probe-stage2-ram.py tested distinct 256-byte patterns at 0x44000000 and 0x44001000, verified no alias between those two locations, verified SRAM code unchanged, then restored original bytes and checked readback. Passed on the physical stick. scripts/probe-stage2-ram-bulk.py uses individual 256-byte writes, checks each ACK, reads entire test range, compares deterministic SHAKE256 pattern and restores original range in finally. First 64 KiB attempt failed comparison but restoration verified. Four subsequent 64 KiB attempts passed with identical expected SHA256 b17f80e6217572afa6a222203d63673e82d250020436537f7e36d4f52c66996f and verified restoration. A 256 KiB test at 0x44000000 failed: 201051 differing bytes, 853 of 1024 blocks differed, only 281 distinct returned blocks. Restoration to initial bytes was verified. The 64 KiB baseline SHA256 de2f256064a0af797747c2b97505dc0b9f3df0de4f489eac731c23ae9ca9cc31 and 256 KiB baseline 8a39d2abd3999ab73c34db2476849cddf303ce389b35826850f9a700589b4a90 are all-zero ranges. Restoration to zeros does not prove reliable DRAM. Possible causes include missing DRAM initialization, cache effects, memory mapping or protocol faults; no cause proven. Do not execute a kernel from this memory yet. No eMMC writes, no jump executed. Logs remain local in build/stage2-ram*.log. All tests are bounded to the known lab target; the external timeout can interrupt restoration if transport hangs.

### Immediate versus delayed RAM readback and original EMI metadata

2026-12-01: Actual hardware, existing Stage2 session. Original local preloader backup has EMMC_BOOT at offset 0, BRLYT at 0x200, GFH file header at 0x800, MTK_BLOADER_INFO_v20 at 0x19594 and MTK_BIN at 0x195f8. The local mtkclient DAconfig.m_extract_emi parser (legacy mode, no connection) extracted EMI version 20 (0x14), 1504 bytes, SHA256 4d545ce03f570f32e4e129bcf05f4f3405d7644af8726552ee8ef2b1e4cf652c, saved locally as recovery-ufi/emi-extracted-unverified.bin under mtkclient. Original firmware and extracted bytes not committed; the source dump may be corrupt, so parser success does not establish validity. Previous DA logs report external DRAM type 2, size 0x10000000, chip select 0, ret 0; this is reported size, not memory integrity evidence.

Extended test scripts/probe-stage2-ram-interleaved.py compares every 256-byte block immediately after write, then all blocks after completing a 256 KiB range. First run: 65/1024 immediate failures, 891/1024 delayed failures, 714 all-zero delayed blocks. Second run with read-width comparison: 62/1024 immediate failures, 912/1024 delayed failures, 613 all-zero blocks, 194601 incorrect bytes. All 8 sampled failing blocks remained incorrect with 256-, 64- and 4-byte read requests. Restore to initial all-zero range verified after both runs. Immediate mismatch indices show repeated 4 KiB alignment (16 blocks), but the cause is not established. Results support further investigation of DRAM initialization/cache/address mapping; read-size reduction alone does not solve the sampled failures. Stage2 disassembly indicates bulk memory writes copy from a local buffer, and reads call a USB send routine directly with target address; no explicit DRAM initialization identified in those command paths. Do not equate protocol ACK with verified memory storage. No new jump, no persistent writes. Next useful experiment: initialize RAM using the original preloader/compatible DA path, then repeat a non-destructive RAM integrity probe before transferring a kernel. No arbitrary EMI register writes performed.

### Regular preloader/legacy DA path: reversible RAM integrity tests

2026-12-01: Cycled only the verified UFI port and its empty USB3 peer. Ran scripts/start-da-ram-probe.sh, selecting MTK_DA_V5.bin and supplying original local preloader.bin for EMI metadata. The real device enumerated as 0e8d:2000, mtkclient reported regular Preloader-Mode and successfully uploaded legacy DA stages. The DA reported 256 MiB external DRAM. No explicit ENABLE_DRAM/EMI upload logged; cannot conclude the extracted EMI data was actually applied. The preloader file was not executed as a separate payload or flashed. Original Stage2 session was replaced by legacy DA.

Read-only probes using CLI and scripts/probe-da-ram-readonly.py: seven addresses, three reads of 256 bytes each, all repeatable. DA program bytes at 0x40000000; <<<RAM_RW>>> marker at 0x44000000, 0x46000000, 0x46010000 and 0x48000000. Repeated markers are not proof of aliasing; avoid these addresses for writes. DA loader region starts at 0x40000000. Candidate scratch area at 0x46011000 selected away from observed DA code and markers; free RAM is not globally established. scripts/probe-da-ram-write.py: two reversible 32-bit patterns passed immediate and 250 ms delayed readback; neighboring and sampled distant addresses unchanged. scripts/probe-da-ram-block.py: 4096 and 32768-byte deterministic patterns via individual legacy DA word transactions, immediate and 500 ms delayed readback both byte-identical; original nonzero contents and watched ranges restored and verified. 4096-byte pattern SHA256 d911f12a4895c6c8ab44ebe8d136951aa707bba48ebc458e44711563c6e37d24; 32768-byte pattern SHA256 6c66fd0f91ec031cdea357f8820b6d5c870c716bee27b67a8487b2db766e640f. Actual logs under build/da-ram*.log and local mtkclient recovery-ufi/da-ram-probe.log; raw logs not committed. These tests are encouraging but not directly equivalent to failing Stage2 256 KiB tests (different transfer path, size, address and initialization state). No proof yet that all DRAM is reliable or that EMI/cache was root cause. Need larger verified transfers, a safe RAM execution/boot path preserving initialization, and reliable storage reads. No persistent flash write or kernel jump performed. DA stays active. External timeout can interrupt restoration if transport stalls.

### Larger DA RAM test and next execution-path candidate

2026-12-01: Extended scripts/probe-da-ram-block.py to 262144 bytes, retaining per-word ACK checks, two baseline reads, immediate/delayed comparison, watch ranges and verified restoration. Started on physical stick using the existing regular-preloader legacy DA at 0x46011000. Local log build/da-ram-block-256k.log; exit file build/da-ram-block-256k.exit. Two complete baseline reads matched, SHA256 bcd2c3b6da2f4a166710090875276c96c4226a890682fa2d41c4ed0eede0df1f. Test pattern writes completed; full readback and restoration pending at the time of this entry. Do not interrupt or reset the stick while the test is active. The external timeout can interrupt restoration.

Offline inspection of mtkclient f591dcf: legacy boot_to() is unimplemented. Upstream pl.bin (SHA256 330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed) is a separate preloader-stage payload; its disassembly includes memory read/write and jump handlers. MT6735/0x335 configuration uses preloader payload address 0x40200000. Prepared scripts/start-plstage-probe.sh, guarded by successful completion and restoration of the 256 KiB test, verified lab USB port and pinned payload digest. It selects the resident preloader USB PID 0x2000 and does not execute the saved preloader backup. Prepared scripts/probe-plstage-readonly.py to check launch marker, code readback and repeatability before any larger transfers. Both scripts are syntax-checked only at this stage. No new flash writes, no kernel jump, and no confirmed plstage launch yet.

256 KiB DA test completed with exit 0. Both immediate and delayed readback had zero differing bytes; SHA256 1f746d8111464e0d4ed662ae542d317674f05e1d92e323b5583b999dc70b70ed. Original bytes and watch ranges restored and verified. This is a physical UFI RAM test via the regular preloader and legacy DA word access. It does not establish full RAM health or prove the cause of previous Stage2 errors.
