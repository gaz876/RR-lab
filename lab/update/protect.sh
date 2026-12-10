#!/bin/sh
# Root-only manual lab acceptance. No install or floor update.
# Caller supplies independently verified local facts; not a public RPC.
set -efu
[ "$#" -eq 11 ] && [ "$1" = "--protect" ] || exit 2
shift
[ "$(id -u)" = 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
conf=/etc/rr-update
protected=/tmp/rr-update-protected
store="$conf/store"
capture="$protected/capture"
gid="$(id -g rrupdate)" || exit 2
[ "$gid" -gt 0 ] || exit 2
allowed() {
    [ ! -L "$conf" ] && [ -d "$conf" ] && [ "$(stat -c '%u:%g:%a' "$conf")" = "0:$gid:750" ] || return 1
    [ ! -e "$conf/.enabled-next" ] && [ ! -L "$conf/.enabled-next" ] || return 1
    [ ! -e "$conf/.policy-value" ] && [ ! -L "$conf/.policy-value" ] || return 1
    m="$conf/enabled"
    [ ! -L "$m" ] && [ -f "$m" ] && [ "$(stat -c '%u:%g:%a:%h:%s' "$m")" = "0:$gid:640:1:2" ] || return 1
    [ "$(od -An -tx1 "$m" | tr -d ' \n')" = 310a ]
}
[ "${10}" = trusted-clock ] || exit 2
allowed || exit 2
for d in "$protected" "$store"; do
    [ ! -L "$d" ] && [ -d "$d" ] && [ "$(stat -c '%u:%g:%a' "$d")" = "0:0:700" ] || exit 3
done
[ ! -L /tmp ] && [ "$(stat -c '%u:%a' /tmp)" = "0:1777" ] || exit 3
for d in "$capture" "$store/.pending" "$store/ready"; do [ ! -e "$d" ] && [ ! -L "$d" ] || exit 6; done
key="$conf/trusted.pub"
[ ! -L "$key" ] && [ -f "$key" ] && [ "$(stat -c '%u:%g:%a:%h' "$key")" = "0:$gid:640:1" ] || exit 3
[ "$(stat -c '%s' "$key")" -gt 0 ] && [ "$(stat -c '%s' "$key")" -le 512 ] || exit 3
for n in rr-protect manifest.uc discover.uc; do
    mode=644; [ "$n" != rr-protect ] || mode=755
    [ ! -L "$here/$n" ] && [ -f "$here/$n" ] && [ "$(stat -c '%u:%a:%h' "$here/$n")" = "0:$mode:1" ] || exit 3
done
# No concurrent cooperative promotion or recovery; abandoned lock is review-only.
mkdir -m 700 "$protected/.lock" 2>/dev/null || exit 6
cleanup() { rmdir "$protected/.lock" 2>/dev/null || :; }
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
timeout -s KILL 16 "$here/rr-protect" --capture >/dev/null 2>/dev/null || exit 3
# From here no file from the unprivileged directory is used again.
timeout -s KILL 5 usign -V -q -p "$key" -m "$capture/manifest.txt" -x "$capture/manifest.sig" >/dev/null 2>/dev/null || exit 3
seq="$(sed -n '5s/^sequence=//p' "$capture/manifest.txt")"
asset="$(sed -n '13s/^asset=//p' "$capture/manifest.txt")"
verify_local() {
    clock="${10}"
    set -- "$1" "$2" "$3" "$4" "$5" "$6" "$7" "$8" "$9" "$seq" "$clock"
    timeout -s KILL 3 ucode -- "$here/manifest.uc" "$@" <"$capture/manifest.txt" 2>/dev/null
}
selection="$(verify_local "$@")" || exit 3
size="$(wc -c <"$capture/package.bin" | tr -d ' \n')"
digest="$(printf '%s' "$selection" | timeout -s KILL 3 ucode -- "$here/discover.uc" --bind "$1" "$seq" "$size" "$asset" 2>/dev/null)" || exit 3
hash="$(timeout -s KILL 5 sha256sum "$capture/package.bin")" || exit 3
[ "${hash%% *}" = "$digest" ] || exit 3
allowed || exit 2
timeout -s KILL 16 "$here/rr-protect" --persist >/dev/null 2>/dev/null || exit 3
# Keep root capture and .pending for recovery; no ready or installation permission.
printf '%s\n' '{"state":"protected_pending"}'
