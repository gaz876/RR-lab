#!/bin/sh
# Manual lab candidate only, never root. No raw log files, ACL changes or remote transport.
set -eu
[ "$#" -eq 1 ] && [ "$1" = "--observe" ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
uid="$(id -u rrdiag)" || exit 2
gid="$(id -g rrdiag)" || exit 2
[ "$uid" -gt 0 ] && [ "$gid" -gt 0 ] || exit 2
[ "$(id -u)" = "$uid" ] && [ "$(id -g)" = "$gid" ] || exit 2
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
. "$here/../luci/cache-policy.sh"
rr_cache_enabled && [ "$group" = "$gid" ] || exit 2
unavailable() { printf '%s\n' '{"v":1,"state":"unavailable"}'; }
for c in logread ucode timeout mktemp; do command -v "$c" >/dev/null 2>&1 || { unavailable; exit 0; }; done
dir="$(mktemp -d /tmp/rr-vpn-observe.XXXXXX)" || { unavailable; exit 0; }
trap 'rm -rf "$dir"' EXIT
trap 'exit 1' HUP INT TERM
# Raw logs exist only in the pipe. Status file contains one exit code, never logs.
# -l is the last 100 messages from the whole ring, not 100 matching VPN messages.
# -e uses upstream basic regex on the message, not the timestamp/priority.
# Exact classifier checks the tag/priority again. Never follow, write, or stream remotely.
result="$(
    (
        rc=0
        timeout -s KILL 3 logread -l 100 -e '^\(podkop\|sing-box\)\(\[[0-9][0-9]*\]\)\?: ' 2>/dev/null || rc=$?
        printf '%s\n' "$rc" >"$dir/status"
    ) | timeout -s KILL 3 ucode "$here/vpn-log-classify.uc" 2>/dev/null
)" || { unavailable; exit 0; }
[ -f "$dir/status" ] && [ "$(cat "$dir/status")" = 0 ] || { unavailable; exit 0; }
[ -n "$result" ] && [ "$(printf '%s' "$result" | wc -c)" -le 1024 ] || { unavailable; exit 0; }
rr_cache_enabled || exit 2
printf '%s\n' "$result"
