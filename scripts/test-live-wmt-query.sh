#!/bin/bash
# Only the exact known live lab allocation. Never bypass address guard.
# The query module currently hardcodes WINDOW=0x4e000000; a reboot needs requalification.
set -euo pipefail
cd "$(dirname "$0")/.."
case ${1:-} in
 mapping) args='' ;;
 pc) args='sample_pc=1' ;;
 query) args='query=1' ;;
 wake) args='query=1 wake=1' ;;
 *) echo 'Usage: test-live-wmt-query.sh mapping|pc|query|wake [known_hosts]' >&2; exit 2 ;;
esac
s=(ssh -i "$HOME/.ssh/id_openstick_lab" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=yes -o UserKnownHostsFile="${2:-build/linux-first-boot/pio-clean/known_hosts}" root@10.77.0.2)
p=build/lab-wmt-query/lab_wmt_query.ko
h=$(sha256sum "$p" | cut -d' ' -f1)
"${s[@]}" 'set -e; test "$(tr "\000" "\n" </proc/device-tree/compatible | head -1)" = hilan,ufi6735w-v1.1; test "$(cat /sys/module/lab_consys_emi/parameters/window_base)" = 0x4e000000; test "$(cat /sys/block/mmcblk1/ro)" = 1; ! grep -q "^/dev/mmcblk1" /proc/mounts; grep -q "^/dev/mmcblk0p1 /mnt/openstick-sd vfat ro," /proc/mounts; cat >/tmp/lab_wmt_query-guarded.ko' < "$p"
"${s[@]}" "set -e; test \"\$(sha256sum /tmp/lab_wmt_query-guarded.ko | cut -d' ' -f1)\" = $h; test \"\$(cat /sys/module/lab_consys_emi/parameters/window_base)\" = 0x4e000000; sync; if grep -q '^lab_wmt_query ' /proc/modules; then rmmod lab_wmt_query; fi; rc=0; insmod /tmp/lab_wmt_query-guarded.ko $args || rc=\$?; dmesg | tail -35; for a in 0x10000320 0x10203190 0x102031b8 0x10006014 0x10006614; do printf '%s ' \"\$a\"; busybox devmem \"\$a\" 32; done; cat /sys/class/udc/*/state; exit \$rc"
