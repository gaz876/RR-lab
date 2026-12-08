#!/bin/sh
# Separate, manual-only v3 candidate; no automatic active network probes.
set -eu
[ "$#" -eq 1 ] && [ "$1" = "--network" ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
dir="$(mktemp -d /tmp/rr-snapshot-v3.XXXXXX)" || exit 3
trap 'rm -rf "$dir"' EXIT
trap 'exit 1' HUP INT TERM
command -v ucode >/dev/null 2>&1 && command -v timeout >/dev/null 2>&1 || exit 3
(ulimit -f 8; timeout -s KILL 45 /bin/sh "$here/../snapshot/collect.sh") >"$dir/base" 2>/dev/null || exit 3
(ulimit -f 8; timeout -s KILL 18 /bin/sh "$here/../network/collect.sh") >"$dir/passive" 2>/dev/null || : >"$dir/passive"
(ulimit -f 8; timeout -s KILL 5 /bin/sh "$here/../network/listeners.sh") >"$dir/listeners" 2>/dev/null || : >"$dir/listeners"
timeout -s KILL 3 ucode "$here/encode.uc" "$dir/base" "$dir/passive" "$dir/listeners" 2>/dev/null
