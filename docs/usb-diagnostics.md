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
