#!/bin/sh
# Trusted local owner-only publisher. Reads sanitized snapshot on stdin.
# Never invoke a collector as root; no RPC, scheduling, network or config changes.
set -eu
[ "$#" -eq 1 ] && [ "$1" = "--publish" ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
owner=0
dir=/tmp/rr-diagnostics-view
[ "$(id -u)" = "$owner" ] || exit 2
for cmd in ucode timeout stat mktemp mv chmod rm wc; do command -v "$cmd" >/dev/null 2>&1 || exit 3; done
[ ! -L /tmp ] && [ "$(stat -c '%u:%a' /tmp)" = "0:1777" ] || exit 3
[ ! -L "$dir" ] && [ -d "$dir" ] && [ "$(stat -c '%u:%a' "$dir")" = "$owner:700" ] || exit 3
dst="$dir/snapshot.json"
if [ -e "$dst" ] || [ -L "$dst" ]; then
    [ ! -L "$dst" ] && [ -f "$dst" ] && [ "$(stat -c '%u:%a:%h' "$dst")" = "$owner:600:1" ] || exit 3
fi
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
tmp="$(mktemp "$dir/.snapshot.XXXXXX")" || exit 3
trap 'rm -f "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
# Private regular temporary file; no partial data ever published.
if ! (ulimit -S -f 8 && timeout -s KILL 3 ucode "$here/publish.uc") >"$tmp" 2>/dev/null; then exit 3; fi
size="$(wc -c <"$tmp")"
[ "$size" -gt 0 ] && [ "$size" -le 2049 ] || exit 3
chmod 600 "$tmp" || exit 3
[ "$(stat -c '%u:%a:%h' "$tmp")" = "$owner:600:1" ] || exit 3
# Only trusted owner can change this directory. Same directory => atomic rename.
# No fsync durability claim: /tmp cache is deliberately ephemeral.
mv -f "$tmp" "$dst" || exit 3
