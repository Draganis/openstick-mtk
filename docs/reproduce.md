# Reproduction
The known checkout is ~/opt/mtkclient at the revision in README. Existing working tree is modified; do not reapply patches blindly. On a clean checkout, git apply patches/mtkclient-diagnostics.patch and git apply patches/stage1-readback.patch (absolute patch paths as needed). The former includes diagnostic-only DA packet-size/checksum and USB slow-mode changes, not all are required for Stage2.
Build in a separate copy of src/stage1: install gcc-arm-none-eabi and binutils-arm-none-eabi without recommends; run make DSTPATH=fixed CFLAGS='-std=gnu99 -Os -mthumb -mcpu=cortex-a9 -fno-builtin-printf -fno-strict-aliasing -fno-builtin-memcpy -fPIE -mno-unaligned-access -Wall -Wextra -DNDEBUG' fixed/generic_stage1_payload.bin. On swimputer the existing build is in ~/opt/mtkclient/recovery-ufi/stage1-build/fixed.
Run sudo scripts/start-stage2.sh only when the stick is enumerated on the documented port and no other diagnostic client is active. The script checks IDs, cycles only the target port and its empty peer, and starts the waiting loader before port enable. Check its reported log for verification and successful Stage2 start. Script syntax checked; wrapper not yet independently executed (equivalent commands tested successfully).
Verify RAM: from checkout sudo timeout 15 .venv/bin/python stage2.py memread 0x201000 0x100 --filename recovery-ufi/ram-check.bin; compare with first 256 bytes of mtkclient/payloads/stage2.bin. Raw data stays out of Git.

## Known-good clean PIO boot (physical UFI)

The working image is the exact PIO.BIN in `manifests/pio-diagnostic.sha256` (19413000 bytes). The source configuration is `configs/mt6735-pio-diagnostic.config`. Use `bash scripts/build-pio-kernel.sh` for a separate kernel build; a new build can differ by timestamp/build number, so verify artifact hash, image header, and fixed length/tail assumptions before using it. Original KERNEL.BIN remains the diagnostic fallback.

With the original SD files and verified PIO.BIN on the card, and the guarded resident preloader session active on the lab port, execute on swimputer from the repository:

```bash
set -euo pipefail
sha256sum -c manifests/pio-diagnostic.sha256
bash scripts/build-boot-load.sh 8
bash scripts/build-boot-ram-probes.sh
bash scripts/build-linux-handoff.sh
bash scripts/prepare-linux-handoff-dtb.sh
py="$HOME/opt/mtkclient/.venv/bin/python"
for f in BOARD.DTB INITRD.GZ; do
  sudo -n timeout 40 "$py" -u scripts/probe-boot-load.py "$f"
done
for off in 00000000 00200000 00400000 00600000 00800000 00a00000 00c00000 00e00000 01000000; do
  sudo -n timeout 40 "$py" -u scripts/probe-boot-load.py PIO.BIN --offset "0x$off" --length 0x200000
done
sudo -n timeout 40 "$py" -u scripts/probe-boot-load.py PIO.BIN --offset 0x01200000
sudo -n timeout 70 "$py" -u scripts/probe-boot-ram-sha256.py --pio-kernel
sudo -n timeout 30 "$py" -u scripts/boot-linux-sram.py --launch --pio-kernel
```

Expected USB gadget 1d6b:0104, MAC 02:77:00:00:01, host 10.77.0.1/30 and stick 10.77.0.2/30. Check the exact physical USB path and use a separate known_hosts file for each ephemeral SSH host key; never disable host-key checking globally. For the live SD overlay, build `bash scripts/build-lab-sd-overlay.sh --pio-kernel` against the known matching kernel, transfer the module over SSH, verify SHA256, then insmod only on the experimental board with both MMC nodes initially disabled. Check exact SD type/geometry (62333952 sectors, partition start 2048, length 62331904) before mounting the partition read-only. The overlay's fixed 3.3V supply is a logical description of an already powered rail, not a measured voltage or a permanent board definition. Unmount and sync before a controlled port recycle. See detailed hardware results in docs/usb-diagnostics.md.
