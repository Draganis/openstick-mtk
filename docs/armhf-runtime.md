# ARMHF runtime investigation
2026-12-01

The reference wmt_loader is ARM EABI5 hard-float, requires GLIBC_2.4, libc.so.6 and /lib/ld-linux-armhf.so.3. Mainline board configuration has CONFIG_COMPAT=y; QEMU test configuration does not yet enable it.

Downloaded Ubuntu libc6-armhf-cross 2.43-2ubuntu2cross1 with apt-get download and extracted using dpkg-deb -x into build/armhf-runtime/sysroot. No host package installation or global security setting change.

Running the extracted libc.so.6 with qemu-arm -L succeeds and reports glibc 2.43. Dynamic linker --list against wmt_loader fails with exit 127, failed to map segment from shared object. ELF is ET_EXEC with first LOAD at 0x8000. Low virtual address is a hypothesis, not a confirmed cause. The initial qemu-arm /usr/bin/true test was invalid because that executable is native host architecture.

No WMT loader functionality or physical WLAN has been validated. No radio firmware loaded and no eMMC writes. Package hash is recorded in manifests/armhf-runtime.sha256.

## Native hardware ABI verified (2026-12-02)

Clean PIO kernel Device 057, ARM64 CONFIG_COMPAT=y, CONFIG_COMPAT_BINFMT_ELF=y; vm.mmap_min_addr=4096. Built minimal AArch32 Linux EABI syscall probe from payloads/arm32-userspace-probe.S using arm-none-eabi-as/ld, ELF32 ARM entry 0x10000. Transferred it, extracted ARMHF glibc 2.43 linker and libc, and previously hash-verified reference wmt_loader via SSH into /tmp/openstick-armhf (RAM only). All four file SHA256 checks passed on device. Native syscall write/exit emitted OPENSTICK_ARM32_SYSCALL_OK; native ARMHF linker --version succeeded; ld-linux-armhf.so.3 --library-path . --list ./wmt_loader resolved both libc.so.6 and the interpreter. No need to modify mmap_min_addr, no QEMU or emulation. wmt_loader left mode 0644 and program main never executed: --list only proves mapping/dependency resolution, not WMT ioctls or firmware compatibility. Reproduction scripts/test-live-armhf.sh. Evidence build/radio-bringup/armhf-live.log. No radio firmware uploaded or started.
