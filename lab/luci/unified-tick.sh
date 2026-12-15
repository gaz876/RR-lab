#!/bin/sh
# Single collection, validated local publication, optional non-root transport.
set -eu
[ "$#" -eq 1 ] || exit 2
case "$1" in --local-only|--allow-cloud) mode="$1";; *) exit 2;; esac
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
[ "$(id -u)" = 0 ] || exit 2
here=/usr/libexec/rr-diagnostics-v3/lab/luci
dir=/tmp/rr-diagnostics-view
. "$here/cache-policy.sh"
rr_cache_enabled || exit 2
for cmd in timeout stat mktemp mkdir rmdir rm wc; do command -v "$cmd" >/dev/null 2>&1 || exit 3; done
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
[ ! -L "$here/drop-privileges" ] && [ -f "$here/drop-privileges" ] && [ -x "$here/drop-privileges" ] || exit 3
[ "$(stat -c '%u:%a:%h' "$here/drop-privileges")" = "0:755:1" ] || exit 3
# Fixed native helper clears groups and drops real/effective/saved IDs.
# Root opens only its private capture file. No SUID or arbitrary exec.
# Give nested collectors room for bounded raw replies; retain a finite hard
# ceiling after dropping privileges and the final 2049-byte acceptance gate.
if ! (ulimit -S -f 256 && ulimit -H -f 256 && ulimit -S -f 8 && timeout -s KILL 92 "$here/drop-privileges") >"$tmp" 2>/dev/null; then exit 3; fi
size="$(wc -c <"$tmp")"
[ "$size" -gt 0 ] && [ "$size" -le 2049 ] || exit 3
rr_cache_enabled || exit 2
/bin/sh "$here/publish.sh" --publish <"$tmp" || exit 3
# Best-effort bounded local RAM history, independent of cloud permissions/failure.
# Failure must never block the fresh cache or transport.
if [ -f "$here/history-append.sh" ]; then
    /bin/sh "$here/history-append.sh" <"$dir/snapshot.json" >/dev/null 2>/dev/null || :
fi
# The exact canonical bytes in the trusted root-owned cache are used for transport.
# Do not publish a second snapshot or rerun collection on network failures.
[ "$mode" = "--allow-cloud" ] || exit 0
rr_cloud_enabled || exit 0
rc=0
timeout -s KILL 20 "$here/drop-privileges" --send-snapshot <"$dir/snapshot.json" >/dev/null 2>/dev/null || rc=$?
case "$rc" in
    0|2) exit 0;; # disabled between publication and transport is not a cache failure
    5) exit 5;;   # credential failure
    6) exit 7;;   # rate limit, distinct from local overlap
    *) exit 8;;   # network/validation failure, local cache retained
esac
