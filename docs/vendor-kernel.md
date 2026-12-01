# Vendor kernel research (2026-12-01)

Official Orange Pi 4G-IOT Linux kernel: https://github.com/orangepi-xunlong/OrangePi4G-iot_kernel
Pinned revision: fd56f2dfa7b44175599189a56b057a51cfebcc1d
Version: 3.18.19. Reference files downloaded into build/vendor-reference; recursive tree in build/vendor-tree.json.
Reference configs: arch/arm/configs/bd6737m_35g_b_m0_defconfig and arch/arm64/configs/bd6735m_65_b_m0_defconfig. Both enable CONSYS_6735, COMBO_WIFI, ECCCI and CCMNI. ARM32 reference explicitly enables ECCCI_CLDMA.
Original system image firmware directories not readable with debugfs; original radio firmware remains unverified. Reference board is not identical to UFI. No radio drivers compiled or loaded yet. Keep mainline/QEMU work separate; legacy kernel is experimental and not suitable for exposed production use without security maintenance.
