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
