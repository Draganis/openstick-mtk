# Vendor kernel research (2026-12-01)

Official Orange Pi 4G-IOT Linux kernel: https://github.com/orangepi-xunlong/OrangePi4G-iot_kernel
Pinned revision: fd56f2dfa7b44175599189a56b057a51cfebcc1d
Version: 3.18.19. Reference files downloaded into build/vendor-reference; recursive tree in build/vendor-tree.json.
Reference configs: arch/arm/configs/bd6737m_35g_b_m0_defconfig and arch/arm64/configs/bd6735m_65_b_m0_defconfig. Both enable CONSYS_6735, COMBO_WIFI, ECCCI and CCMNI. ARM32 reference explicitly enables ECCCI_CLDMA.
Original system image firmware directories not readable with debugfs; original radio firmware remains unverified. Reference board is not identical to UFI. No radio drivers compiled or loaded yet. Keep mainline/QEMU work separate; legacy kernel is experimental and not suitable for exposed production use without security maintenance.

## Radio reference files
External repository: https://github.com/orangepi-xunlong/OrangePi4G-iot_external
Pinned revision: 4c8d5d5fc21dfcfd44b63951843326f445bd870c
Five WLAN/connectivity reference files downloaded into build/vendor-reference/firmware. All five match the Git blob hashes in the external repository tree. SHA256 manifest: manifests/orangepi-radio-reference.sha256.
wmt_loader is ARM32 EABI5 hard-float, dynamically linked against libc.so.6 and ld-linux-armhf.so.3. ARM64 userspace alone is insufficient. Board-specific WMT configuration and radio calibration are not verified; do not assume reference configuration is suitable for the UFI board. LTE modem/DSP candidates are listed in build/vendor-external-tree.json but have not been downloaded or tested. No radio firmware loaded, no flash modifications.

See [live radio bring-up](radio-bringup.md) for verified AP/PMIC register state and native ARMHF results.
