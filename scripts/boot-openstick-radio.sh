#!/bin/bash
# Start from the already active, documented resident preloader session.
# No USB port power cycle or eMMC writes are performed by this wrapper.
set -euo pipefail
cd "$(dirname "$0")/.."
mode=${1:-patch}
case "$mode" in bare|prepare|patch) ;; *) echo 'Usage: boot-openstick-radio.sh [bare|prepare|patch]' >&2; exit 2;; esac
port=/sys/bus/usb/devices/1-2.3.2
iface=enx027700000001
[[ $(cat "$port/idVendor") == 0e8d && $(cat "$port/idProduct") == 2000 ]]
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
# The initramfs generates an ephemeral SSH key on each boot. Pin only on the
# exact isolated lab USB path, never globally disable host-key checking.
ready() {
 [[ -r "$port/idVendor" && -r "$port/idProduct" && $(cat "$port/idVendor") == 1d6b && $(cat "$port/idProduct") == 0104 ]] &&
 [[ $(readlink -f "/sys/class/net/$iface/device") == "$(readlink -f "$port")/1-2.3.2:1.0" ]] &&
 ip route get 10.77.0.2 | grep -q "dev $iface src 10.77.0.1"
}
umask 077
mkdir -p build/radio-boots
run=$(mktemp -d build/radio-boots/boot.XXXXXXXX)
for ((i=0;i<30;i++)); do
 if ready && ssh-keyscan -T 2 -t ed25519 10.77.0.2 > "$run/known_hosts.tmp" 2>/dev/null && [[ -s "$run/known_hosts.tmp" ]] && ready; then
  awk '/^#/ || NF == 0 {next} NF != 3 || $1 != "10.77.0.2" || $2 != "ssh-ed25519" {bad=1; next} {n++} END {if(bad || n != 1) exit 1}' "$run/known_hosts.tmp"
  mv "$run/known_hosts.tmp" "$run/known_hosts"
  break
 fi
 sleep 1
done
[[ -s "$run/known_hosts" ]]
ssh-keygen -lf "$run/known_hosts"
# Physical-path trust, not independent out-of-band authentication.
if [[ $mode == bare ]]; then
 echo "Bare Linux boot: pinned host key at $run/known_hosts"
else
 bash scripts/restore-openstick-radio.sh "$mode" "$run/known_hosts" 2>&1 | tee "$run/radio.log"
fi
