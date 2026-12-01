#!/bin/bash
# Lab-only recovery of previously verified UFI port after Linux disconnect.
set -euo pipefail
cd /home/lacha/opt/mtkclient
p=/sys/bus/usb/devices/1-2.3/1-2.3:1.0/1-2.3-port2
peer=$(readlink -f "$p/peer")
[[ -f "$p/disable" && -f "$peer/disable" && ! -e "$p/device/idVendor" && ! -e "$peer/device/idVendor" ]]
[[ $(cat "$p/disable") == 0 && $(cat "$peer/disable") == 0 ]]
# Require most recent device on exact port to have been a MediaTek preloader.
python3 - <<'PY'
import subprocess,re
s=subprocess.check_output(['dmesg','--color=never'],text=True);lines=[l for l in s.splitlines() if 'usb 1-2.3.2:' in l];found=[l for l in lines if 'New USB device found' in l];assert found and 'idVendor=0e8d, idProduct=2000' in found[-1];assert 'USB disconnect' in lines[-1]
PY
restore(){ echo 0 > "$peer/disable"; echo 0 > "$p/disable"; }; trap restore EXIT
echo 1 > "$p/disable"; echo 1 > "$peer/disable"; sleep 6
[[ ! -e .state ]] || mv .state ".state.before-linux-recovery-$(date +%s)"
log=recovery-ufi/plstage-ram-probe.log
nohup timeout 90 .venv/bin/python -u mtk.py plstage --vid 0x0e8d --pid 0x2000 > "$log" 2>&1 </dev/null &
sleep 2; restore
