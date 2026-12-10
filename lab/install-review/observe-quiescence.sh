#!/bin/sh
# Inert independent supervisor observer. Not a proof that descendants exited.
# The separate owner-controlled supervisor must serialize service operations.
set -efu
[ "$#" -eq 1 ] && [ "$(id -u)" = 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
token="$1"
[ "${#token}" -eq 64 ] || exit 2
case "$token" in *[!0-9a-f]*) exit 2;; esac
here=/usr/libexec/rr-install-supervisor
parser="$here/procd-state.uc"
for dir in /usr /usr/libexec "$here"; do
    [ ! -L "$dir" ] && [ -d "$dir" ] && [ "$(stat -c '%u:%g:%a' "$dir")" = 0:0:755 ] || exit 3
done
for file in "$parser" "$here/rr-install-gate"; do
    mode=644; [ "$file" != "$here/rr-install-gate" ] || mode=755
    [ ! -L "$file" ] && [ -f "$file" ] && [ "$(stat -c '%u:%g:%a:%h' "$file")" = "0:0:$mode:1" ] || exit 3
done
"$here/rr-install-gate" --check "$token" || exit 3
[ ! -L /tmp ] && [ "$(stat -c '%u:%g:%a' /tmp)" = 0:0:1777 ] || exit 3
for dir in /tmp/rr-update-protected /tmp/rr-diagnostics-view; do
    [ ! -L "$dir" ] && [ -d "$dir" ] && [ "$(stat -c '%u:%g:%a' "$dir")" = 0:0:700 ] || exit 3
done
# Regular file, not a pipe: RLIMIT_FSIZE now really bounds ubus output.
# 16 blocks is 8 KiB in ash; even on a shell using 1 KiB blocks,
# the subsequent byte limit still refuses anything over 8192.
capture="$(mktemp -d /tmp/rr-update-protected/.observe.XXXXXXXX)" || exit 3
trap 'rm -f "$capture/response"; rmdir "$capture"' EXIT
trap 'exit 3' HUP INT TERM
[ "$(stat -c '%u:%g:%a' "$capture")" = 0:0:700 ] || exit 3
state(){
    name="$1"
    case "$name" in rr-update|rr-diagnostics-v3);; *) return 1;; esac
    (ulimit -c 0; ulimit -f 16; timeout -s KILL 2 ubus -t 1 call service list "{\"name\":\"$name\"}") > "$capture/response" 2>/dev/null || return 1
    [ "$(stat -c '%s' "$capture/response")" -le 8192 ] || return 1
    timeout -s KILL 2 ucode -- "$parser" "$name" < "$capture/response" || return 1
}
update="$(state rr-update)" || exit 3
diag="$(state rr-diagnostics-v3)" || exit 3
[ "$update" = absent ] && [ "$diag" = absent ] || exit 6
for lock in /tmp/rr-update-protected/.service-lock /tmp/rr-update-protected/.lock /tmp/rr-update-protected/.time-cycle /tmp/rr-update-protected/.time-lock /tmp/rr-diagnostics-view/.tick-lock; do
    [ ! -e "$lock" ] && [ ! -L "$lock" ] || exit 6
done
update="$(state rr-update)" || exit 3
diag="$(state rr-diagnostics-v3)" || exit 3
[ "$update" = absent ] && [ "$diag" = absent ] || exit 6
"$here/rr-install-gate" --check "$token" || exit 3
printf '%s\n' '{"state":"observed_quiescent"}'
