#!/bin/bash
# Start the upstream preloader-specific payload after a completed DA RAM test.
# This changes the volatile session, not the contents of eMMC.
set -euo pipefail
cd /home/lacha/opt/openstick-mtk
[[ $(cat build/da-ram-block-256k.exit) == 0 ]]
grep -q '^DA_RAM_BLOCK_RESTORED' build/da-ram-block-256k.log
! pgrep -f '^/home/lacha/opt/mtkclient/.venv/bin/python -u scripts/probe-da-ram-block.py' >/dev/null
cd /home/lacha/opt/mtkclient
p=/sys/bus/usb/devices/1-2.3/1-2.3:1.0/1-2.3-port2
peer=$(readlink -f "$p/peer")
[[ -f "$p/disable" && -f "$peer/disable" ]]
[[ $(cat "$p/device/idVendor") == 0e8d && $(cat "$p/device/idProduct") == 2000 ]]
[[ ! -e "$peer/device/idVendor" ]]
printf '%s  %s\n' 330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed mtkclient/payloads/pl.bin | sha256sum -c -
[[ ! -e .state ]] || mv .state ".state.before-plstage-$(date +%s)"
restore() { echo 0 > "$peer/disable"; echo 0 > "$p/disable"; }
trap restore EXIT
echo 1 > "$p/disable"
echo 1 > "$peer/disable"
sleep 6
# Use resident preloader only; do not execute the unreliable preloader backup.
log=recovery-ufi/plstage-ram-probe.log
nohup timeout 90 .venv/bin/python -u mtk.py plstage --vid 0x0e8d --pid 0x2000 > "$log" 2>&1 </dev/null &
echo "PID=$! LOG=$log"
sleep 2
restore
