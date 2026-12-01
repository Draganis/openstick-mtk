#!/usr/bin/env bash
# Run as root on swimputer. Only the known stick and its empty USB3 peer are cycled.
set -euo pipefail
cd /home/lacha/opt/mtkclient
p=/sys/bus/usb/devices/1-2.3/1-2.3:1.0/1-2.3-port2
peer=$(readlink -f "$p/peer")
[[ -f "$p/disable" && -f "$peer/disable" ]]
[[ $(cat "$p/device/idVendor") == 0e8d ]]
case $(cat "$p/device/idProduct") in 0003|2000) ;; *) exit 1;; esac
[[ ! -e "$peer/device/idVendor" ]]
restore() { echo 0 > "$peer/disable"; echo 0 > "$p/disable"; }
trap restore EXIT
log="recovery-ufi/stage2-$(date +%Y%m%d-%H%M%S).log"
echo 1 > "$p/disable"
echo 1 > "$peer/disable"
sleep 6
nohup timeout 180 .venv/bin/python -u mtk.py stage --filename recovery-ufi/stage1-build/fixed/generic_stage1_payload.bin --verifystage2 True > "$log" 2>&1 </dev/null &
echo "PID=$! LOG=$log"
sleep 2
restore
