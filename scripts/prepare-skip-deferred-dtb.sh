#!/bin/bash
# Diagnostic only. Do not use as a permanent driver-init workaround.
set -euo pipefail
cd "$(dirname "$0")/.."
p=build/linux-first-boot
printf '%s  %s\n' 9f1fadb7f3edb399695f801434651eb2c149d72731a9dfc9154888c7f9b4082f "$p/board.dtb" | sha256sum -c -
cp "$p/board.dtb" "$p/board-skip-deferred.dtb"
args=$(fdtget -t s "$p/board.dtb" /chosen bootargs)
fdtput -t s "$p/board-skip-deferred.dtb" /chosen bootargs "$args initcall_blacklist=deferred_probe_initcall"
printf '%s  %s\n' 2079149dfcec45b788ae9fa2fef51ec3d122733e182a3c71089f945a4b4d8c7f "$p/board-skip-deferred.dtb" | sha256sum -c -
