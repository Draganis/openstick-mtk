#!/bin/bash
# Require the new allocator ABI before staging the module. Never replace a live allocator.
# Keep exact known live address guard until new-boot hardware qualification.
set -euo pipefail
cd "$(dirname "$0")/.."
case ${1:-} in
 start) args='start_cpu=1' ;;
 query) args='start_cpu=1 query=1' ;;
 full) args='start_cpu=1 query=1 full_probe=1' ;;
 clock) args='start_cpu=1 query=1 full_probe=1 clock_probe=1' ;;
 patch) args='start_cpu=1 query=1 full_probe=1 full_patch=1' ;;
 *) echo 'Usage: test-live-consys-start.sh start|query|full|clock|patch [known_hosts]' >&2; exit 2 ;;
esac
s=(ssh -i "$HOME/.ssh/id_openstick_lab" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=yes -o UserKnownHostsFile="${2:-build/linux-first-boot/pio-clean/known_hosts}" root@10.77.0.2)
"${s[@]}" 'grep -q "[[:space:]]openstick_consys_emi_base[[:space:]]" /proc/kallsyms' || { echo "New allocator ABI absent; stop without changing live stick" >&2; exit 2; }
p=build/lab-consys-start/lab_consys_start.ko
h=$(sha256sum "$p" | cut -d' ' -f1)
"${s[@]}" 'set -e; test "$(tr "\000" "\n" </proc/device-tree/compatible | head -1)" = hilan,ufi6735w-v1.1; test "$(cat /sys/module/lab_consys_emi/parameters/window_base)" = 0x4e000000; if test -e /sys/block/mmcblk1; then test "$(cat /sys/block/mmcblk1/ro)" = 1; else test "$(tr "\000" "\n" </proc/device-tree/soc/mmc@11230000/status)" = disabled; test ! -e /sys/class/mmc_host/mmc1; test ! -d /sys/module/lab_emmc_overlay; test "$(cat /sys/block/mmcblk0/device/type)" = SD; fi; ! grep -q "^/dev/mmcblk1" /proc/mounts; test "$(cat /sys/block/mmcblk0/device/type)" = SD; test "$(cat /sys/block/mmcblk0/size)" = 62333952; test "$(cat /sys/class/block/mmcblk0p1/start)" = 2048; test "$(cat /sys/class/block/mmcblk0p1/size)" = 62331904; grep -Eq "^/dev/mmcblk0p1 /mnt/openstick(-sd)? vfat ro," /proc/mounts; ! grep -Eq "^/dev/mmcblk0(p[0-9]+)? [^ ]+ [^ ]+ rw," /proc/mounts; cat >/tmp/lab_consys_start-guarded.ko' < "$p"
"${s[@]}" "set -e; test \"\$(sha256sum /tmp/lab_consys_start-guarded.ko | cut -d' ' -f1)\" = $h; test \"\$(cat /sys/module/lab_consys_emi/parameters/window_base)\" = 0x4e000000; sync; if grep -q '^lab_consys_start ' /proc/modules; then rmmod lab_consys_start; fi; rc=0; insmod /tmp/lab_consys_start-guarded.ko $args || rc=\$?; dmesg | tail -35; for a in 0x10212018 0x10000320 0x10203190 0x102031b8 0x10006014 0x10006614; do printf '%s ' \"\$a\"; busybox devmem \"\$a\" 32; done; cat /sys/class/udc/*/state; exit \$rc"
