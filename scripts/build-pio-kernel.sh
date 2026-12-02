#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(git -C sources/linux rev-parse HEAD) == a62a3e8f93c1f1d047167c6944339732ffa38f54 ]]
[[ -z $(git -C sources/linux status --porcelain) ]]
p=build/mt6735-pio-diagnostic
if [[ ! -d "$p" ]]; then
 mkdir -p build
 if [[ -d build/mt6735-diagnostic ]]; then cp -a --reflink=auto build/mt6735-diagnostic "$p"; else mkdir -p "$p"; fi
fi
cp configs/mt6735-pio-diagnostic.config "$p/.config"
make -C sources/linux O="$PWD/$p" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- olddefconfig
cmp configs/mt6735-pio-diagnostic.config "$p/.config"
make -j"${JOBS:-4}" -C sources/linux O="$PWD/$p" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- Image
sha256sum "$p/arch/arm64/boot/Image"
