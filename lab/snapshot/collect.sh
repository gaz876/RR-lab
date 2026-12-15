#!/bin/sh
# Lab-only v2 envelope. Not installed, activated, or network connected.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
root="$(CDPATH= cd -- "$here/../.." && pwd)"
dir="$(mktemp -d /tmp/rr-snapshot.XXXXXX)" || exit 1
trap 'rm -rf "$dir"' EXIT
trap 'exit 1' HUP INT TERM
command -v ucode >/dev/null 2>&1 && command -v timeout >/dev/null 2>&1 || exit 3
(ulimit -S -f 8 && timeout -s KILL 3 /bin/sh "$root/src/sample.sh") >"$dir/telemetry" 2>/dev/null || exit 3
(ulimit -S -f 8 && timeout -s KILL 8 /bin/sh "$root/src/inventory.sh") >"$dir/inventory" 2>/dev/null || : >"$dir/inventory"
(ulimit -S -f 8 && timeout -s KILL 25 /bin/sh "$root/lab/services/collect.sh") >"$dir/services" 2>/dev/null || : >"$dir/services"
timeout -s KILL 3 ucode "$here/encode.uc" "$dir/telemetry" "$dir/inventory" "$dir/services" 2>/dev/null
