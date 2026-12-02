#!/bin/sh
# Run only on the experimental UFI while its kernel pwrap node is disabled.
# WACS2 read transactions only; no PMIC register writes or regulator changes.
set -eu
[ "$(tr '\000' '\n' </proc/device-tree/compatible | head -1)" = hilan,ufi6735w-v1.1 ]
[ "$(tr -d '\000' </proc/device-tree/soc/pwrap@10001000/status)" = disabled ]
[ "$(tr -d '\000' </proc/device-tree/soc/pwrap@10001000/compatible)" = mediatek,mt6735m-pwrap ]
[ ! -e /sys/bus/platform/devices/10001000.pwrap ]
[ ! -e /sys/bus/platform/devices/10001000.pwrap:pmic ]
read32(){ busybox devmem "$1" 32; }
[ "$(( $(read32 0x10001004) ))" -eq 1 ]
[ "$(( $(read32 0x10001098) ))" -eq 1 ]
[ "$(( $(read32 0x1000109c) ))" -eq 1 ]
wait_fsm(){
 n=0
 while [ "$n" -lt 50 ]; do
  val=$(read32 0x100010a4)
  if [ "$(( (val >> 16) & 7 ))" -eq "$1" ]; then
   if [ "$1" -ne 0 ] || [ "$((val & 0x300000))" -eq "$((0x300000))" ]; then return 0; fi
  fi
  n=$((n+1)); sleep 0.01
 done
 echo WACS2_TIMEOUT >&2; return 1
}
read_pmic(){
 case "$1" in 0x0200|0x0202|0x0a0e|0x0a10|0x0a12|0x0a14|0x0a3a|0x0a5a|0x0a1c|0x0a20) ;; *) return 2;; esac
 wait_fsm 0
 [ "$(( val & 0x300000 ))" -eq "$((0x300000))" ]
 cmd=$(( ($1 >> 1) << 16 ))
 [ "$((cmd & 0x80000000))" -eq 0 ]
 busybox devmem 0x100010a0 32 "$cmd"
 wait_fsm 6
 result=$((val & 65535))
 busybox devmem 0x100010a8 32 1
 wait_fsm 0
 printf 'PMIC_READ %s 0x%04x\n' "$1" "$result"
}
for pass in 1 2; do
 echo PASS="$pass"
 for a in 0x0200 0x0202 0x0a0e 0x0a10 0x0a12 0x0a14 0x0a3a 0x0a5a 0x0a1c 0x0a20; do read_pmic "$a"; done
done
