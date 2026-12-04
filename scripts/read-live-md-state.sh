#!/bin/sh
# Read-only AP-side MD1 state. No access to modem bank2 MMIO or PMIC writes.
set -eu
[ "$(tr '\000' '\n' </proc/device-tree/compatible | head -1)" = hilan,ufi6735w-v1.1 ]
for pass in 1 2; do
 echo PASS="$pass"
 for a in 0x10000300 0x10000304 0x10000308 0x1000030c 0x10000338 0x10006284 0x1000660c 0x10006610 0x10000048 0x102031f0 0x102031f8; do
  printf '%s ' "$a"; busybox devmem "$a" 32
 done
done
