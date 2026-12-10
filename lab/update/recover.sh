#!/bin/sh
# Manual root-only recovery/promotion candidate. Trusted local facts required.
# No install, network, automatic provisioning, deletion or reset.
set -efu
[ "$#" -eq 9 ] && [ "$1" = --recover ] && [ "$(id -u)" = 0 ] || exit 2
shift
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
conf=/etc/rr-update
protected=/tmp/rr-update-protected
store="$conf/store"
gid="$(id -g rrupdate)" || exit 2
[ "$gid" -gt 0 ] && [ "$8" = trusted-clock ] || exit 2
fw="$1"
case "$fw" in 3.12.4|4.6.4) ;; *) exit 3;; esac
exists() { [ -e "$1" ] || [ -L "$1" ]; }
allowed() {
    [ ! -L "$conf" ] && [ -d "$conf" ] && [ "$(stat -c '%u:%g:%a' "$conf")" = "0:$gid:750" ] || return 1
    ! exists "$conf/.enabled-next" && ! exists "$conf/.policy-value" || return 1
    m="$conf/enabled"
    [ ! -L "$m" ] && [ -f "$m" ] && [ "$(stat -c '%u:%g:%a:%h:%s' "$m")" = "0:$gid:640:1:2" ] || return 1
    [ "$(od -An -tx1 "$m" | tr -d ' \n')" = 310a ]
}
rootdir() { [ ! -L "$1" ] && [ -d "$1" ] && [ "$(stat -c '%u:%g:%a' "$1")" = 0:0:700 ]; }
rootfile() {
    [ ! -L "$1" ] && [ -f "$1" ] && [ "$(stat -c '%u:%g:%a:%h' "$1")" = 0:0:600:1 ] || return 1
    n="$(stat -c '%s' "$1")"
    [ "$n" -gt 0 ] && [ "$n" -le "$2" ]
}
allowed || exit 2
[ ! -L /tmp ] && [ "$(stat -c '%u:%a' /tmp)" = 0:1777 ] || exit 3
rootdir "$protected" && rootdir "$store" || exit 3
key="$conf/trusted.pub"
[ ! -L "$key" ] && [ -f "$key" ] && [ "$(stat -c '%u:%g:%a:%h' "$key")" = "0:$gid:640:1" ] || exit 3
[ "$(stat -c '%s' "$key")" -gt 0 ] && [ "$(stat -c '%s' "$key")" -le 512 ] || exit 3
for name in rr-state-sync manifest.uc discover.uc; do
    mode=644; [ "$name" != rr-state-sync ] || mode=755
    [ ! -L "$here/$name" ] && [ -f "$here/$name" ] && [ "$(stat -c '%u:%g:%a:%h' "$here/$name")" = "0:0:$mode:1" ] || exit 3
done
mkdir -m 700 "$protected/.lock" 2>/dev/null || exit 6
trap 'rmdir "$protected/.lock" 2>/dev/null || :' EXIT
trap 'exit 1' HUP INT TERM
# Four ASCII fields, single canonical line. Owner provisions baseline separately.
read_floor() {
    file="$1"
    rootfile "$1" 256 || return 1
    [ "$(wc -l <"$1" | tr -d ' ')" = 1 ] || return 1
    LC_ALL=C grep -Eq '^(3\.12\.4|4\.6\.4) (0|[1-9][0-9]{0,9}) (0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})-(0|[1-9][0-9]{0,3}) [a-f0-9]{64}$' "$1" || return 1
    record="$(cat "$1")"
    set -- $record
    [ "$#" -eq 4 ] && [ "$1" = "$fw" ] && [ "$2" -le 2147483647 ] || return 1
    [ "$(stat -c '%s' "$file")" -eq "$(printf '%s\n' "$record" | wc -c)" ] || return 1
    printf '%s\n' "$record"
}
floor="$(read_floor "$store/floor")" || exit 3
floor_seq="$(printf '%s\n' "$floor" | cut -d ' ' -f2)"
floor_ver="$(printf '%s\n' "$floor" | cut -d ' ' -f3)"
slot="$store/.pending"
ready=0
if exists "$store/ready"; then
    ! exists "$slot" && ! exists "$store/.floor-next" || exit 6
    slot="$store/ready"; ready=1
elif ! exists "$slot"; then
    ! exists "$store/.floor-next" || exit 6
    printf '%s\n' '{"state":"idle"}'; exit 0
fi
rootdir "$slot" || exit 3
# Include hidden entries in exact-set check; untrusted names never interpreted.
set_count="$(find "$slot" -mindepth 1 -maxdepth 1 -print | wc -l | tr -d ' ')"
[ "$set_count" = 3 ] || exit 3
rootfile "$slot/manifest.txt" 2048 && rootfile "$slot/manifest.sig" 512 && rootfile "$slot/package.bin" 2097152 || exit 3
timeout -s KILL 5 usign -V -q -p "$key" -m "$slot/manifest.txt" -x "$slot/manifest.sig" >/dev/null 2>/dev/null || exit 3
seq="$(sed -n '5s/^sequence=//p' "$slot/manifest.txt")"
ver="$(sed -n '4s/^version=//p' "$slot/manifest.txt")"
asset="$(sed -n '13s/^asset=//p' "$slot/manifest.txt")"
hash="$(sha256sum "$slot/manifest.txt")" || exit 3
candidate="$fw $seq $ver ${hash%% *}"
check_seq="$floor_seq"; check_ver="$floor_ver"
if [ "$candidate" = "$floor" ]; then
    ! exists "$store/.floor-next" || exit 6
    # Exact same-floor identity only; still verify installed version and expiry.
    check_seq=0; check_ver=0.0.0-0
else
    [ "$ready" = 0 ] || exit 3
fi
selection="$(timeout -s KILL 3 ucode -- "$here/manifest.uc" "$1" "$2" "$3" "$4" "$5" "$6" "$check_seq" "$check_ver" "$7" "$seq" "$8" <"$slot/manifest.txt" 2>/dev/null)" || exit 3
size="$(wc -c <"$slot/package.bin" | tr -d ' ')"
digest="$(printf '%s' "$selection" | timeout -s KILL 3 ucode -- "$here/discover.uc" --bind "$fw" "$seq" "$size" "$asset" 2>/dev/null)" || exit 3
hash="$(timeout -s KILL 5 sha256sum "$slot/package.bin")" || exit 3
[ "${hash%% *}" = "$digest" ] || exit 3
allowed || exit 2
if [ "$ready" = 1 ]; then
    printf '%s\n' '{"state":"ready"}'; exit 0
fi
if [ "$candidate" != "$floor" ]; then
    if exists "$store/.floor-next"; then
        next="$(read_floor "$store/.floor-next")" || exit 6
        [ "$next" = "$candidate" ] || exit 6
    else
        (set -C; printf '%s\n' "$candidate" >"$store/.floor-next") || exit 3
    fi
    allowed || exit 2
    timeout -s KILL 16 "$here/rr-state-sync" --floor || exit 3
fi
allowed || exit 2
timeout -s KILL 16 "$here/rr-state-sync" --ready || exit 3
printf '%s\n' '{"state":"ready"}'
