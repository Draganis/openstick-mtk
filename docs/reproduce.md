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

## Persistent radio staging and patch experiment (2026-12-04)

The existing SD layout contains `openstick/firmware/reference/` (both OrangePi E1 ROM patches), `openstick/modules/` and `openstick/radio-init.sh` (byte-identical to `scripts/openstick-radio-init.sh`). Keep the original boot files unchanged. The script runs in the RAM Linux rootfs and verifies board, kernel, exact SD geometry, RO mount, eMMC absence/RO, and pinned SHA256 for both firmware files and all five required modules before copying. The newer `pmic-diagnostic.ko` is installed as `lab_pmic_wrapper.ko` in RAM, not the older SD binary. It stages to `/lib/firmware/openstick/` and `/lib/modules/$(uname -r)/openstick/`, then loads missing prerequisites in order. `prepare` only stages and loads dependencies; `patch` additionally executes the experimental full-mode reference patch transfer once per boot and records success/failure in `/run/openstick-patch-attempt/result`. A timeout stops without retry. Even a successful diagnostic probe performs power rollback and is not a permanent running WLAN driver.

On an already booted stick with SD mounted RO:

```sh
sh /mnt/openstick/openstick/radio-init.sh prepare
# Explicit patch experiment (once per boot):
sh /mnt/openstick/openstick/radio-init.sh patch
```

On swimputer, `bash scripts/restore-openstick-radio.sh prepare <known_hosts>` bootstraps the SD overlay from the exact PIO-compatible host artifact if needed, mounts the card RO, verifies the SD script against Git, and runs it over pinned SSH. Use `patch` instead of `prepare` to also send both patches. For the next **host-assisted** boot from the already established resident preloader session, use `bash scripts/boot-openstick-radio.sh patch` instead of the manual known-good boot command sequence above; it then discovers and pins the new ephemeral SSH key only on the verified isolated lab USB path, restores the SD bundle, and attempts the patches. `prepare` is an alternative to skip the experimental transfer. The wrapper was syntax checked but not tested through a new boot; the restoration helper and SD script were tested on the live stick. No changes to INITRD.GZ or fixed-length loader assumptions; the current initramfs cannot access SD until the external overlay is loaded, so this is not yet a standalone boot-time service. A patch timeout returns a nonzero status while Linux/SSH may remain operational. See radio-bringup.md for the observed failure.

Update: patch mode now uses the qualified no-clock option (`patch_no_clock=1`), with post-patch HCR verification. The SD bundle has the new pinned module and `.previous` backups of the old module, script and manifest. The host boot wrapper was tested successfully on the second controlled reboot (USB device067), after correcting its SSH-keyscan comment handling; it automatically restored the SD bundle and completed the patch probe. Both fresh-boot patch tests returned success, but the diagnostic intentionally rolls power back afterward. Still host-assisted, not autonomous.

Experimental post-patch modes (not deployed on SD): build `scripts/build-lab-consys-start.sh`, archive resulting module separately from the qualified SD bundle, boot using `scripts/boot-openstick-radio.sh prepare`, then on the verified fresh stick stage the experimental module in RAM and execute `insmod /tmp/post-patch-init.ko start_cpu=1 query=1 full_probe=1 full_patch=1 patch_no_clock=1 post_patch_init=1 post_patch_wake=1`. Alternative: omit wake or replace with `post_patch_filter=1`. Keep exact board/kernel/SD read-only/eMMC absent/EMI window guards from earlier test scripts, ensure no existing CONSYS start or VCN33 driver, verify transferred SHA256, and make only one attempt per fresh boot. All three experiments reached the first post-patch HCR but subsequent operations timed out; calibration code remains untested. See radio-bringup.md. The known-good persistent SD `patch` mode still uses the previous qualified module; current source includes opt-in experimental code and therefore a different build hash. Do not overwrite the SD manifest just to match an experimental build.

Direct-calibration/EMI diagnosis (experimental): `bash scripts/build-lab-consys-start.sh` now builds the snapshot-enabled allocator and start module; archive both in a separate lab directory, preserve baseline SD binaries. `bash scripts/build-lab-consys-emi-trace.sh` builds trace collector against the new allocator Module.symvers. After clean exact-port reboot into resident preloader, use `bash scripts/boot-openstick-radio.sh bare` to boot and pin the new SSH key without loading modules. Verify board/kernel, physical USB path, empty module list and absent eMMC, stage/hash-check new allocator and load it before invoking `bash scripts/restore-openstick-radio.sh prepare <known_hosts>`. Verify actual allocator window0x4e000000, snapshot ABI, SD RO, no start or VCN33 module and no existing `/run/openstick-patch-attempt`, then create attempt directory and load staged experimental start module with `start_cpu=1 query=1 full_probe=1 full_patch=1 patch_no_clock=1 post_patch_init=1 direct_cal=1 emi_diag=1`. Add `early_cal_rails=1` for the tested early-supply variant. Both tests timed out on calibration; never retry in the same boot. After rollback, load verified `lab_consys_emi_trace.ko`, read `dmesg | grep 'openstick EMI'`, unload collector. Collector tested twice; it reads existing coherent allocation only, not hardware registers. The persistent SD boot path remains on previous qualified no-clock diagnostic, and does not automatically use these experiments. See radio-bringup.md for hashes/results.

Stage trace experiment: build the new start module with the snapshot-enabled allocator as documented above, archive separately, boot bare and load the new allocator before prepare. Use the same one-attempt-per-boot board/kernel/SD/EMI/SSH checks. Module args: `start_cpu=1 query=1 full_probe=1 full_patch=1 patch_no_clock=1 emi_diag=1 stage_trace=1 rom_heartbeat=1`. For the inter-patch control use `inter_patch_probe=1` instead of `rom_heartbeat=1`. Both experiments completed patch pair transfer but timed out after the first post-pair HCR. The ROM and first-patch controls passed all six heartbeats. Read `dmesg | grep 'openstick stage'` for buffered stage samples, use documented rollback checks. The persistent SD bundle is unchanged; do not install experimental binaries as the default. See radio-bringup.md for hashes and timing/sequence caveats.

Sequence-shift controls extend the stage trace experiment: replace rom_heartbeat/inter_patch_probe with `seq_shift=1`, or `seq_shift=3 immediate_heartbeat=1`. Both tested on fresh boots, same hash/board/SD/allocator checks and one attempt per boot; both failed second post-pair HCR despite different sequence positions and no artificial delay in immediate variant. See radio-bringup.md. No SD update.
