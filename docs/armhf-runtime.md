# ARMHF runtime investigation
2026-12-01

The reference wmt_loader is ARM EABI5 hard-float, requires GLIBC_2.4, libc.so.6 and /lib/ld-linux-armhf.so.3. Mainline board configuration has CONFIG_COMPAT=y; QEMU test configuration does not yet enable it.

Downloaded Ubuntu libc6-armhf-cross 2.43-2ubuntu2cross1 with apt-get download and extracted using dpkg-deb -x into build/armhf-runtime/sysroot. No host package installation or global security setting change.

Running the extracted libc.so.6 with qemu-arm -L succeeds and reports glibc 2.43. Dynamic linker --list against wmt_loader fails with exit 127, failed to map segment from shared object. ELF is ET_EXEC with first LOAD at 0x8000. Low virtual address is a hypothesis, not a confirmed cause. The initial qemu-arm /usr/bin/true test was invalid because that executable is native host architecture.

No WMT loader functionality or physical WLAN has been validated. No radio firmware loaded and no eMMC writes. Package hash is recorded in manifests/armhf-runtime.sha256.
