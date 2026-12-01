# QEMU validation

2026-12-01: Linux 7.3.0-rc3+ boots on QEMU virt, Cortex-A53, 256 MiB RAM. BusyBox init executes; shell commands and poweroff work. CONFIG_BINFMT_SCRIPT is required for /init. Use -nic none to avoid missing efi-virtio.rom. Shell job control is not available yet. This does not validate physical UFI hardware.

Log: build/qemu-boot.log
