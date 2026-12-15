#!/bin/sh
# Called only by the unified tick while holding its lock; root-owned tmpfs.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
[ "$(id -u)" = 0 ] || exit 2
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
dir=/tmp/rr-diagnostics-view
. "$here/cache-policy.sh"
rr_cache_enabled || exit 2
[ ! -L /tmp ] && [ "$(stat -c '%u:%a' /tmp)" = "0:1777" ] || exit 3
[ ! -L "$dir" ] && [ -d "$dir" ] && [ "$(stat -c '%u:%a' "$dir")" = "0:700" ] || exit 3
[ ! -L "$dir/.tick-lock" ] && [ -d "$dir/.tick-lock" ] && [ "$(stat -c '%u:%a' "$dir/.tick-lock")" = "0:700" ] || exit 3
dst="$dir/history.json"
if [ -e "$dst" ] || [ -L "$dst" ]; then
    [ ! -L "$dst" ] && [ -f "$dst" ] && [ "$(stat -c '%u:%a:%h' "$dst")" = "0:600:1" ] || exit 3
    [ "$(stat -c '%s' "$dst")" -le 132000 ] || exit 3
fi
# Fixed staging name, no accumulation if a killed operation leaves a file.
# Any abandoned staging requires review; never automatically remove unknown files.
tmp="$dir/.history-next"
( set -C; : >"$tmp" ) 2>/dev/null || exit 3
trap 'rm -f "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
[ ! -L "$tmp" ] && [ -f "$tmp" ] && [ "$(stat -c '%u:%a:%h' "$tmp")" = "0:600:1" ] || exit 3
if ! (ulimit -S -f 264 && timeout -s KILL 3 ucode "$here/history-append.uc") >"$tmp" 2>/dev/null; then exit 3; fi
size="$(wc -c <"$tmp")"
[ "$size" -gt 0 ] && [ "$size" -le 132000 ] || exit 3
rr_cache_enabled || exit 2
mv -f "$tmp" "$dst" || exit 3
