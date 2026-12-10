#!/bin/sh
# Local-only owner-controlled candidate. Root only handles pipe output and publication.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
[ "$(id -u)" = 0 ] || exit 2
here=/usr/libexec/rr-diagnostics-v3/lab/luci
dir=/tmp/rr-diagnostics-view
. "$here/cache-policy.sh"
rr_cache_enabled || exit 2
for cmd in su timeout stat mktemp mkdir rmdir rm wc; do command -v "$cmd" >/dev/null 2>&1 || exit 3; done
[ ! -L /tmp ] && [ "$(stat -c '%u:%a' /tmp)" = "0:1777" ] || exit 3
[ ! -L "$dir" ] && [ -d "$dir" ] && [ "$(stat -c '%u:%a' "$dir")" = "0:700" ] || exit 3
uid="$(id -u rrdiag)" || exit 3
gid="$(id -g rrdiag)" || exit 3
[ "$uid" -gt 0 ] && [ "$gid" -gt 0 ] || exit 3
lock="$dir/.tick-lock"
mkdir -m 700 "$lock" 2>/dev/null || exit 6
tmp=''
cleanup() { [ -z "$tmp" ] || rm -f "$tmp"; rmdir "$lock" 2>/dev/null || :; }
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
tmp="$(mktemp "$dir/.collect.XXXXXX")" || exit 3
# Fixed command, no user-controlled shell text; root opens only its private file.
# The child verifies its actual non-root UID/GID and policy before any collection.
if ! (ulimit -f 8; timeout -s KILL 78 su -s /bin/sh -c 'exec /bin/sh /usr/libexec/rr-diagnostics-v3/lab/luci/collect-unprivileged.sh' rrdiag) >"$tmp" 2>/dev/null; then exit 3; fi
size="$(wc -c <"$tmp")"
[ "$size" -gt 0 ] && [ "$size" -le 2049 ] || exit 3
rr_cache_enabled || exit 2
/bin/sh "$here/publish.sh" --publish <"$tmp" || exit 3
