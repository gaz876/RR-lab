#!/bin/sh
# Manual only, not packaged or called by a service. Copy one already approved history.
set -efu
[ "$#" -eq 1 ] && [ "$(id -u)" = 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C PATH
umask 077
uuid="$1"
case "$uuid" in ????????-????-????-????-????????????) ;; *) exit 2;; esac
case "$uuid" in *[!0-9a-f-]*) exit 2;; esac
base=/tmp/rr-diagnostics-view
src="$base/history.json"
mnt=/mnt/rr-lab-ssd
[ ! -L /tmp ] && [ "$(stat -f -c '%t' /tmp)" = 1021994 ] || exit 3
[ ! -L "$base" ] && [ "$(stat -f -c '%t' "$base")" = 1021994 ] &&
 [ "$(stat -c '%u:%a' "$base")" = 0:700 ] || exit 3
[ ! -L "$src" ] && [ -f "$src" ] &&
 [ "$(stat -c '%u:%a:%h' "$src")" = 0:600:1 ] || exit 3
size="$(stat -c %s "$src")"
[ "$size" -gt 0 ] && [ "$size" -le 132000 ] || exit 3
# Keep cwd on the selected filesystem; never re-resolve output by absolute path.
cd -P "$mnt" || exit 3
[ "$(pwd -P)" = "$mnt" ] || exit 3
record="$(awk -v m="$mnt" '$5==m { for(i=7;i<NF;i++) if($i=="-") { count++; if($(i+1)=="ext4" && $4=="/") print $3, $(i+2); break } } END { if(count!=1)exit 1 }' /proc/self/mountinfo)" || exit 3
set -- $record
[ "$#" -eq 2 ] || exit 3
[ "$(stat -c '%Hd:%Ld' .)" = "$1" ] && [ "$(stat -c '%u:%a' .)" = 0:700 ] || exit 3
case "$2" in /dev/sd[a-z][0-9]*) ;; *) exit 3;; esac
case "${2#/dev/}" in *[!a-z0-9]*) exit 3;; esac
case "$1" in ''|*[!0-9:]*) exit 3;; esac
[ -b "$2" ] || exit 3
sys="$(readlink -f "/sys/dev/block/$1")" || exit 3
case "$sys" in /sys/devices/*/usb[0-9]*/*) ;; *) exit 3;; esac
[ "$(blkid -p -s UUID -o value "$2" 2>/dev/null)" = "$uuid" ] || exit 3
# No fallback, overwrite, mkdir, mount, autofill or shared archive directory.
stamp="$(date -u +%Y%m%dT%H%M%SZ)" || exit 3
tmp="$(mktemp .rr-archive.XXXXXXXX)" || exit 3
trap 'rm -f -- "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
(ulimit -S -f 264 && cat "$src") >"$tmp" || exit 3
[ "$(wc -c <"$tmp")" -eq "$size" ] || exit 3
ln -- "$tmp" "rr-history-$stamp.json" || exit 3
printf '%s\n' archived
