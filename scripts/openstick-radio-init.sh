#!/bin/sh
# Run on the UFI, from the verified SD card. BusyBox compatible.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
mode=${1:-prepare}
case "$mode" in prepare|patch) ;; *) echo 'Usage: openstick-radio-init.sh prepare|patch' >&2; exit 2;; esac
fail() { echo "openstick-radio: $*" >&2; exit 1; }
loaded() { grep -q "^$1 " /proc/modules; }
[ "$(id -u)" = 0 ] || fail 'root required'
[ "$(uname -r)" = 7.3.0-rc3-ga62a3e8f93c1 ] || fail 'unexpected kernel'
[ "$(tr '\000' '\n' </proc/device-tree/compatible | head -1)" = hilan,ufi6735w-v1.1 ] || fail 'unexpected board'
[ "$(cat /sys/block/mmcblk0/device/type)" = SD ] && [ "$(cat /sys/block/mmcblk0/size)" = 62333952 ] && [ "$(cat /sys/class/block/mmcblk0p1/start)" = 2048 ] && [ "$(cat /sys/class/block/mmcblk0p1/size)" = 62331904 ] || fail 'unexpected SD geometry'
mountpoint=$(awk '$1=="/dev/mmcblk0p1" && $3=="vfat" && $4 ~ /^ro(,|$)/ {print $2}' /proc/mounts)
case "$mountpoint" in /mnt/openstick|/mnt/openstick-sd) ;; *) fail 'expected read-only SD mount';; esac
! grep -Eq '^/dev/mmcblk0(p[0-9]+)? [^ ]+ [^ ]+ rw(,|$)' /proc/mounts || fail 'SD writable'
if [ -e /sys/block/mmcblk1 ]; then
 [ "$(cat /sys/block/mmcblk1/ro)" = 1 ] || fail 'eMMC writable'
else
 [ "$(tr '\000' '\n' </proc/device-tree/soc/mmc@11230000/status)" = disabled ] && [ ! -e /sys/class/mmc_host/mmc1 ] && ! loaded lab_emmc_overlay || fail 'unexpected eMMC state'
fi
! grep -q '^/dev/mmcblk1' /proc/mounts || fail 'eMMC mounted'
cd "$mountpoint/openstick"
# Pin the exact tested artifacts; a modified SD manifest alone cannot approve another binary.
sha256sum -c <<'HASHES'
0ba9c0c57b90cfbd31bc74af5d6f11371562d19f533cd9d982005646e0401982  modules/lab_sd_overlay.ko
45ca7566594d75989345323f3fd0e0f0a9490054bed62d147f508adcf5a8261a  modules/pmic-diagnostic.ko
588606512cde37d60aca1f086f023aff69efe64ca7178fb6b2e34e607dc28065  modules/lab_vcn18.ko
194b3a50fbd8dd8dd783628b8c68263ae136d5ac55213c2f90ae7a5580fb01c4  modules/lab_consys_emi.ko
52704728ced52dfcd9040da34f2454ffacb6efd4eeabdf97132c63571e23eda8  modules/lab_consys_start.ko
7af862cabb85a2ba80cd6ccf477fd414d9e9d85542bf896c2fa3c45867056176  firmware/reference/ROMv2_lm_patch_1_0_hdr.bin
3dc8d0f6bad90999e5dcc34cfaa76fefbff69d981bb2b7bd1cd79103caf40a16  firmware/reference/ROMv2_lm_patch_1_1_hdr.bin
HASHES
fw=/lib/firmware/openstick
mods=/lib/modules/$(uname -r)/openstick
mkdir -p "$fw" "$mods" /run
for name in ROMv2_lm_patch_1_0_hdr.bin ROMv2_lm_patch_1_1_hdr.bin; do
 cp "firmware/reference/$name" "$fw/$name.new"
 cmp "firmware/reference/$name" "$fw/$name.new"
 mv "$fw/$name.new" "$fw/$name"
done
for name in lab_sd_overlay lab_vcn18 lab_consys_emi lab_consys_start; do
 cp "modules/$name.ko" "$mods/$name.ko.new"
 cmp "modules/$name.ko" "$mods/$name.ko.new"
 mv "$mods/$name.ko.new" "$mods/$name.ko"
done
cp modules/pmic-diagnostic.ko "$mods/lab_pmic_wrapper.ko.new"
cmp modules/pmic-diagnostic.ko "$mods/lab_pmic_wrapper.ko.new"
mv "$mods/lab_pmic_wrapper.ko.new" "$mods/lab_pmic_wrapper.ko"
loaded lab_sd_overlay || fail 'SD overlay missing'
loaded lab_pmic_wrapper || insmod "$mods/lab_pmic_wrapper.ko"
[ -L /sys/bus/platform/devices/10001000.pwrap/driver ] || fail 'PMIC wrapper not bound'
loaded lab_vcn18 || insmod "$mods/lab_vcn18.ko" pulse=0
loaded lab_consys_emi || insmod "$mods/lab_consys_emi.ko"
grep -q '[[:space:]]openstick_consys_emi_base[[:space:]]' /proc/kallsyms || fail 'allocator ABI missing'
[ "$(cat /sys/module/lab_consys_emi/parameters/window_base)" = 0x4e000000 ] || fail 'unqualified EMI window'
echo 'openstick-radio: firmware and modules staged; dependencies ready'
[ "$mode" = patch ] || exit 0
# Diagnostic patch transfer, not a persistent WLAN driver. Do not retry after an ambiguous failure.
[ ! -e /run/openstick-patch-attempt ] || fail 'patch already attempted this boot; review dmesg'
if loaded lab_consys_start; then
 for p in full_patch reference_patch; do
  [ "$(cat /sys/module/lab_consys_start/parameters/$p)" = N ] || fail 'patch probe already resident'
 done
 rmmod lab_consys_start
fi
mkdir /run/openstick-patch-attempt || fail 'concurrent patch attempt'
if insmod "$mods/lab_consys_start.ko" start_cpu=1 query=1 full_probe=1 full_patch=1 patch_no_clock=1; then
 echo 'probe completed (including power rollback; WLAN not enabled)' > /run/openstick-patch-attempt/result
else
 rc=$?
 echo "probe failed: $rc; inspect dmesg; no retry" > /run/openstick-patch-attempt/result
 cat /run/openstick-patch-attempt/result >&2
 exit "$rc"
fi
cat /run/openstick-patch-attempt/result
