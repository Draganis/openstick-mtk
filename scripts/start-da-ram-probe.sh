#!/bin/bash
# Run as root on the lab host. Cycle only the verified UFI port.
set -euo pipefail
cd /home/lacha/opt/mtkclient
p=/sys/bus/usb/devices/1-2.3/1-2.3:1.0/1-2.3-port2
peer=$(readlink -f "$p/peer")
[[ -f "$p/disable" && -f "$peer/disable" ]]
[[ $(cat "$p/device/idVendor") == 0e8d ]]
case $(cat "$p/device/idProduct") in 0003|2000) ;; *) exit 1;; esac
[[ ! -e "$peer/device/idVendor" ]]
[[ ! -e .state ]] || mv .state ".state.before-ram-da-$(date +%s)"
restore() { echo 0 > "$peer/disable"; echo 0 > "$p/disable"; }
trap restore EXIT
echo 1 > "$p/disable"
echo 1 > "$peer/disable"
sleep 6
# Explicitly use the local original preloader for EMI metadata, not as executable.
# Only a read-only RAM query, no flash write command.
log=recovery-ufi/da-ram-probe.log
nohup timeout 90 .venv/bin/python -u mtk.py da peek 0x44000000 0x100 --preloader recovery-ufi/preloader.bin --loader mtkclient/Loader/MTK_DA_V5.bin > "$log" 2>&1 </dev/null &
echo "PID=$! LOG=$log"
sleep 2
restore
