#!/bin/bash
# On swimputer, after the existing host-assisted Linux boot.
set -euo pipefail
cd "$(dirname "$0")/.."
mode=${1:-patch}
case "$mode" in prepare|patch) ;; *) exit 2;; esac
kh=${2:?Usage: restore-openstick-radio.sh prepare|patch known_hosts}
port=/sys/bus/usb/devices/1-2.3.2
iface=enx027700000001
[[ $(cat "$port/idVendor") == 1d6b && $(cat "$port/idProduct") == 0104 ]]
[[ $(readlink -f "/sys/class/net/$iface/device") == "$(readlink -f "$port")/1-2.3.2:1.0" ]]
ip route get 10.77.0.2 | grep -q "dev $iface src 10.77.0.1"
s=(ssh -i "$HOME/.ssh/id_openstick_lab" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$kh" root@10.77.0.2)
p=build/lab-sd-overlay-pio/lab_sd_overlay.ko
printf '%s  %s\n' 0ba9c0c57b90cfbd31bc74af5d6f11371562d19f533cd9d982005646e0401982 "$p" | sha256sum -c -
"${s[@]}" 'test "$(uname -r)" = 7.3.0-rc3-ga62a3e8f93c1 && test "$(tr "\000" "\n" </proc/device-tree/compatible | head -1)" = hilan,ufi6735w-v1.1 && cat >/tmp/openstick-sd-bootstrap.ko' < "$p"
"${s[@]}" 'set -e; echo "0ba9c0c57b90cfbd31bc74af5d6f11371562d19f533cd9d982005646e0401982  /tmp/openstick-sd-bootstrap.ko" | sha256sum -c -; if ! grep -q "^lab_sd_overlay " /proc/modules; then insmod /tmp/openstick-sd-bootstrap.ko; fi; i=0; while [ ! -b /dev/mmcblk0p1 ] && [ "$i" -lt 15 ]; do sleep 1; i=$((i+1)); done; test "$(cat /sys/block/mmcblk0/device/type)" = SD; test "$(cat /sys/block/mmcblk0/size)" = 62333952; test "$(cat /sys/class/block/mmcblk0p1/start)" = 2048; test "$(cat /sys/class/block/mmcblk0p1/size)" = 62331904; if ! grep -q "^/dev/mmcblk0p1 " /proc/mounts; then mkdir -p /mnt/openstick; mount -t vfat -o ro,nosuid,nodev,noexec /dev/mmcblk0p1 /mnt/openstick; fi'
h=$(sha256sum scripts/openstick-radio-init.sh | cut -d' ' -f1)
"${s[@]}" "set -e; m=\$(awk '\$1==\"/dev/mmcblk0p1\" && \$4 ~ /^ro(,|\$)/ {print \$2}' /proc/mounts); case \"\$m\" in /mnt/openstick|/mnt/openstick-sd) ;; *) exit 2;; esac; echo \"$h  \$m/openstick/radio-init.sh\" | sha256sum -c -; sh \"\$m/openstick/radio-init.sh\" $mode"
