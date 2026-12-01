#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/dropbear
cd build/dropbear
archive=dropbear-2025.89.tar.bz2
if [ ! -f "$archive" ]; then curl -fL "https://matt.ucc.asn.au/dropbear/releases/$archive" -o "$archive"; fi
printf '%s  %s\n' 0d1f7ca711cfc336dc8a85e672cab9cfd8223a02fe2da0a4a7aeb58c9e113634 "$archive" | sha256sum -c -
# Hash pins the locally fetched reference source; no independent signature verification.
tar -xjf "$archive"
cd dropbear-2025.89
printf '#define DROPBEAR_SVR_PASSWORD_AUTH 0\n#define DROPBEAR_SVR_PAM_AUTH 0\n' > localoptions.h
./configure --host=aarch64-linux-gnu --enable-static --disable-zlib --enable-bundled-libtom --disable-lastlog --disable-utmp --disable-utmpx --disable-wtmp --disable-wtmpx >../configure.log 2>&1
make -j"${JOBS:-4}" PROGRAMS='dropbear dbclient dropbearkey' MULTI=1 >../build.log 2>&1
file dropbearmulti
