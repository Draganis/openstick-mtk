#!/bin/bash
# Lab-only: cycle the exact running OpenStick USB gadget after clean SD unmount.
set -euo pipefail
cd /home/lacha/opt/mtkclient
p=/sys/bus/usb/devices/1-2.3/1-2.3:1.0/1-2.3-port2
peer=$(readlink -f "$p/peer")
[[ -f "$p/disable" && -f "$peer/disable" && $(cat "$p/disable") == 0 && $(cat "$peer/disable") == 0 ]]
[[ $(cat "$p/device/idVendor") == 1d6b && $(cat "$p/device/idProduct") == 0104 ]]
[[ $(cat "$p/device/manufacturer") == OpenStick-MTK && $(cat "$p/device/product") == 'USB Diagnostic' ]]
[[ ! -e "$peer/device/idVendor" ]]
[[ $(cat /sys/class/net/enx027700000001/address) == 02:77:00:00:00:01 ]]
[[ $(readlink -f /sys/class/net/enx027700000001/device) == *'/1-2.3.2/'* ]]
printf '%s  %s\n' 330de824646e1f49c4784e2f515fcbb1e47132ea7ecc8ceb034c6c4f42e665ed mtkclient/payloads/pl.bin | sha256sum -c -
# Caller must confirm SD unmounted and synced over verified SSH first.
[[ ${1:-} == --sd-unmounted ]]
restore(){ echo 0 > "$peer/disable"; echo 0 > "$p/disable"; }; trap restore EXIT
echo 1 > "$p/disable"; echo 1 > "$peer/disable"; sleep 6
[[ ! -e .state ]] || mv .state ".state.before-live-linux-recovery-$(date +%s)"
log=recovery-ufi/plstage-ram-probe.log
nohup timeout 90 .venv/bin/python -u mtk.py plstage --vid 0x0e8d --pid 0x2000 > "$log" 2>&1 </dev/null &
sleep 2; restore
