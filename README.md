# OpenStick-MTK laboratory
Local research on the HiLAN UFI6735W_V1.1 USB LTE stick, MT6735/MT6737M (hardware code 0x335, DA code 0x6735).
Goal: independently boot Linux and diagnose hardware; no unverified firmware flashing.
Upstream MTKClient: f591dcffa90684ea6e6973c373dd06a8a0a5c640, checkout ~/opt/mtkclient, Python venv .venv.
Raw dumps and original logs remain in ~/opt/mtkclient/recovery-ufi; do not commit modem identifiers, credentials, or raw flash.
See docs/lab-notes.md for observations and patches/ for reproducible changes.

## Documentation index
- docs/lab-notes.md: hardware experiments and observations
- docs/usb-diagnostics.md: physical boot, USB, SSH and microSD evidence
- docs/reproduce.md: reproduction notes
- docs/qemu-test.md: verified ARM64 emulation
- docs/vendor-kernel.md: vendor kernel and radio firmware references
- docs/radio-bringup.md: live CONSYS/MD1 power and PMIC survey
- docs/armhf-runtime.md: ARM32 userspace compatibility tests
- manifests/: artifact checksums
- configs/: build configurations
- patches/: tracked local changes

Current priority: WLAN and LTE bring-up, with eMMC deferred. Reference firmware compatibility is unverified.

Physical Linux milestone: clean PIO kernel boots from microSD with USB Ethernet and key-authenticated SSH; live SD/FAT access verified. Boot still requires a host-assisted preloader session. See docs/reproduce.md.
