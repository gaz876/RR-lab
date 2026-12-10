#!/bin/sh
# Manual target candidate only. No acquisition, scheduler, installer or key writes.
# Trusted exclusive non-root caller supplies independently verified local arguments.
set -eu
[ "$#" -eq 12 ] && [ "$1" = "--verify" ] || exit 2
shift
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
uid="$(id -u rrupdate)" || exit 2
gid="$(id -g rrupdate)" || exit 2
[ "$uid" -gt 0 ] && [ "$gid" -gt 0 ] && [ "$(id -u)" = "$uid" ] && [ "$(id -g)" = "$gid" ] || exit 2
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
conf=/etc/rr-update
source=/tmp/rr-update-work/.incoming
key="$conf/trusted.pub"
for c in stat mktemp usign ucode timeout cat wc; do command -v "$c" >/dev/null 2>&1 || exit 3; done
[ ! -L "$conf" ] && [ -d "$conf" ] && [ "$(stat -c '%u:%g:%a' "$conf")" = "0:$gid:750" ] || exit 3
[ ! -L "$key" ] && [ -f "$key" ] && [ "$(stat -c '%u:%g:%a:%h' "$key")" = "0:$gid:640:1" ] || exit 3
[ "$(stat -c '%s' "$key")" -gt 0 ] && [ "$(stat -c '%s' "$key")" -le 512 ] || exit 3
[ ! -L /tmp ] && [ "$(stat -c '%u:%a' /tmp)" = "0:1777" ] || exit 3
[ ! -L "$source" ] && [ -d "$source" ] && [ "$(stat -c '%u:%g:%a' "$source")" = "$uid:$gid:700" ] || exit 3
for name in manifest.txt manifest.sig; do
    file="$source/$name"
    [ ! -L "$file" ] && [ -f "$file" ] && [ "$(stat -c '%u:%g:%a:%h' "$file")" = "$uid:$gid:600:1" ] || exit 3
    cap=2048
    [ "$name" != manifest.sig ] || cap=512
    n="$(stat -c '%s' "$file")"
    [ "$n" -gt 0 ] && [ "$n" -le "$cap" ] || exit 3
done
# Verify and parse the exact same private copy. No untrusted source name or path.
# Exclusive trusted rrupdate writer required; not a boundary against same-UID code.
tmp="$(mktemp -d /tmp/rr-verify.XXXXXX)" || exit 3
trap 'rm -rf "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
for name in manifest.txt manifest.sig; do
    (ulimit -f 8; timeout -s KILL 2 cat "$source/$name") >"$tmp/$name" 2>/dev/null || exit 3
done
[ "$(wc -c <"$tmp/manifest.txt")" -gt 0 ] && [ "$(wc -c <"$tmp/manifest.txt")" -le 2048 ] || exit 3
[ "$(wc -c <"$tmp/manifest.sig")" -gt 0 ] && [ "$(wc -c <"$tmp/manifest.sig")" -le 512 ] || exit 3
timeout -s KILL 5 usign -V -q -p "$key" -m "$tmp/manifest.txt" -x "$tmp/manifest.sig" >/dev/null 2>/dev/null || exit 3
timeout -s KILL 3 ucode -- "$here/manifest.uc" "$@" <"$tmp/manifest.txt" 2>/dev/null || exit 3
