#!/bin/sh
# Trusted root orchestrator; no installation. Missing local facts fail closed.
set -efu
exit 2 # RR_R7_NAND: no automatic update staging
[ "$#" -eq 0 ] && [ "$(id -u)" = 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
here=/usr/libexec/rr-diagnostics-v3/lab/update
conf=/etc/rr-update
store="$conf/store"
gid="$(id -g rrupdate)" || exit 2
[ "$gid" -gt 0 ] || exit 2
allowed(){
    [ ! -e /etc/rr-install-in-progress ] && [ ! -L /etc/rr-install-in-progress ] || return 1
    [ ! -L "$conf" ] && [ -d "$conf" ] && [ "$(stat -c '%u:%g:%a' "$conf")" = "0:$gid:750" ] || return 1
    [ ! -e "$conf/.enabled-next" ] && [ ! -L "$conf/.enabled-next" ] || return 1
    [ ! -e "$conf/.policy-value" ] && [ ! -L "$conf/.policy-value" ] || return 1
    m="$conf/enabled"
    [ ! -L "$m" ] && [ -f "$m" ] && [ "$(stat -c '%u:%g:%a:%h:%s' "$m")" = "0:$gid:640:1:2" ] || return 1
    [ "$(od -An -tx1 "$m" | tr -d ' \n')" = 310a ]
}
allowed || exit 2
for f in rr-update-facts rr-update-drop acquire.sh protect.sh recover.sh rr-time-refresh.sh; do
    mode=644; case "$f" in rr-update-facts|rr-update-drop) mode=755;; esac
    [ ! -L "$here/$f" ] && [ -f "$here/$f" ] && [ "$(stat -c '%u:%g:%a:%h' "$here/$f")" = "0:0:$mode:1" ] || exit 3
done
# Provider must independently establish live identity, native
# installed version and trusted time on every invocation. Never source/eval it.
facts(){
    raw="$(timeout -s KILL 10 "$here/rr-update-facts")" || return $?
    [ "${#raw}" -le 160 ] || return 1
    printf '%s\n' "$raw" | grep -Eq '^(3\.12\.4 24\.10\.8|4\.6\.4 25\.12\.6) mediatek/filogic aarch64_cortex-a53 (apk|opkg) (0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})-r(0|[1-9][0-9]{0,3}) [0-9]{10} trusted-clock$' || return 1
    set -- $raw
    [ "$#" -eq 8 ] && [ "$raw" = "$*" ] || return 1
    case "$1:$2:$5" in 3.12.4:24.10.8:opkg|4.6.4:25.12.6:apk);; *) return 1;; esac
    [ "$7" -ge 1700000000 ] && [ "$7" -le 4102444800 ] || return 1
    printf '%s\n' "$raw"
}
rc=0
first="$(facts)" || rc=$?
if [ "$rc" -eq 4 ]; then
    # Only a clock-specific failure after identity verification permits refresh.
    # No refresh when the service is disabled, identity unknown or package invalid.
    allowed || exit 2
    /bin/sh "$here/rr-time-refresh.sh" >/dev/null || exit $?
    allowed || exit 2
    first="$(facts)" || exit 3
elif [ "$rc" -ne 0 ]; then
    exit 3
fi
set -- $first
identity="$1 $2 $3 $4 $5 $6"
# Recovery precedes every network attempt; a ready candidate blocks polling.
state="$(/bin/sh "$here/recover.sh" --recover "$@")" || exit $?
case "$state" in '{"state":"ready"}') exit 0;; '{"state":"idle"}');; *) exit 3;; esac
# recover.sh validated this exact root-owned floor under the exclusive trusted
# service convention. Manual root operations must not run while service runs.
floor="$(cat "$store/floor")" || exit 3
set -- $floor
[ "$#" -eq 4 ] || exit 3
floor_seq="$2"; floor_ver="$3"
acquire_args(){
    set -- $1
    "$here/rr-update-drop" "$1" "$2" "$3" "$4" "$5" "$6" "$floor_seq" "$floor_ver" "$7" "$8"
}
allowed || exit 2
acquire_args "$first" >/dev/null || exit $?
allowed || exit 2
fresh="$(facts)" || exit 3
set -- $fresh
[ "$1 $2 $3 $4 $5 $6" = "$identity" ] || exit 3
[ "$(cat "$store/floor")" = "$floor" ] || exit 6
/bin/sh "$here/protect.sh" --protect "$1" "$2" "$3" "$4" "$5" "$6" "$floor_seq" "$floor_ver" "$7" "$8" >/dev/null || exit $?
allowed || exit 2
fresh="$(facts)" || exit 3
set -- $fresh
[ "$1 $2 $3 $4 $5 $6" = "$identity" ] || exit 3
/bin/sh "$here/recover.sh" --recover "$@" >/dev/null
