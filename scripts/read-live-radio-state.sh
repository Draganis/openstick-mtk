#!/bin/sh
# AP always-on registers only, no access to the unqualified radio MMIO aperture.
set -eu
[ "$(tr '\000' '\n' </proc/device-tree/compatible | head -1)" = hilan,ufi6735w-v1.1 ]
for pass in 1 2; do
 echo PASS="$pass"
 for a in 0x10006280 0x10006284 0x1000660c 0x10006610 0x10000220 0x10000228 0x10212018 0x10000048 0x10001004 0x10001098 0x1000109c 0x100010a4; do
  printf '%s ' "$a"; busybox devmem "$a" 32
 done
done
