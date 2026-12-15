#!/bin/sh
# Local-only pilot loop for inert r7. Never performs a cloud-enabled tick.
set -efu
[ "$#" -eq 1 ] && [ "$(id -u)" = 0 ] || exit 2
case "$1" in --prepare-boot|--run) action="$1";; *) exit 2;; esac
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
here=/usr/libexec/rr-diagnostics-v3/lab/luci
conf=/etc/rr-diagnostics
cache=/tmp/rr-diagnostics-view
exists(){ [ -e "$1" ] || [ -L "$1" ]; }
dir(){ [ ! -L "$1" ] && [ -d "$1" ] && [ "$(stat -c '%u:%g:%a' "$1")" = "$2" ]; }
# Only these known vendor parents can use 0775. The checker itself is outside them.
vendor_parent(){
    [ ! -L "$1" ] && [ -d "$1" ] || return 1
    case "$(stat -c '%u:%g:%a' "$1")" in
        0:0:755) return 0;;
        0:0:775) ;;
        *) return 1;;
    esac
    case "$1" in /|/etc|/usr/libexec) ;; *) return 1;; esac
    for d in /usr /usr/sbin; do
        [ ! -L "$d" ] && [ -d "$d" ] && [ "$(stat -c '%u:%g:%a' "$d")" = 0:0:755 ] || return 1
    done
    checker=/usr/sbin/rr-vendor-parent
    [ ! -L "$checker" ] && [ -f "$checker" ] &&
      [ "$(stat -c '%u:%g:%a:%h' "$checker")" = 0:0:755:1 ] && "$checker" "$1"
}
file(){ [ ! -L "$1" ] && [ -f "$1" ] && [ "$(stat -c '%u:%g:%a:%h' "$1")" = "$2:1" ]; }
uid="$(id -u rrdiag)" || exit 3
gid="$(id -g rrdiag)" || exit 3
[ "$uid" -gt 0 ] && [ "$gid" -gt 0 ] || exit 3
for p in / /usr /etc /usr/libexec /usr/libexec/rr-diagnostics-v3 /usr/libexec/rr-diagnostics-v3/lab "$here"; do vendor_parent "$p" || exit 3; done
for p in unified-tick.sh cache-policy.sh publish.sh publish.uc history-append.sh history-append.uc; do file "$here/$p" 0:0:644 || exit 3; done
file "$here/drop-privileges" 0:0:755 || exit 3
. "$here/cache-policy.sh"
rr_ram_ready || exit 3
policy(){
    ! exists /etc/rr-install-in-progress || return 1
    dir "$conf" "0:$gid:750" || return 1
    for p in enabled v2-enabled .v3-policy-next .v3-cloud-next; do ! exists "$conf/$p" || return 1; done
    file "$conf/v3-enabled" "0:$gid:640" && file "$conf/v3-cloud-enabled" "0:$gid:640" || return 1
    [ "$(stat -c '%s' "$conf/v3-enabled")" = 2 ] && [ "$(stat -c '%s' "$conf/v3-cloud-enabled")" = 2 ] || return 1
    [ "$(od -An -tx1 "$conf/v3-enabled" | tr -d ' \n')" = 310a ] &&
    [ "$(od -An -tx1 "$conf/v3-cloud-enabled" | tr -d ' \n')" = 300a ]
}
policy || exit 3
dir /tmp 0:0:1777 || exit 3
if [ "$action" = --prepare-boot ]; then
    if ! exists "$cache"; then mkdir -m 700 "$cache" || exit 3; fi
    dir "$cache" 0:0:700 && ! exists "$cache/.tick-lock" || exit 3
    printf '%s\n' local_cache_ready
    exit 0
fi
dir "$cache" 0:0:700 || exit 3
stopping=0
sleeper=''
request_stop(){
    stopping=1
    if [ -n "$sleeper" ]; then kill "$sleeper" 2>/dev/null || :; fi
}
trap request_stop TERM INT
while [ "$stopping" -eq 0 ]; do
    # Disabled/unknown policy pauses collection; never changes the policy.
    if policy && dir "$cache" 0:0:700; then
        rc=0
        [ "$stopping" -eq 0 ] || break
        /bin/sh "$here/unified-tick.sh" --local-only &
        tick="$!"
        wait "$tick" || rc=$?
        if [ "$stopping" -ne 0 ]; then
            trap '' TERM INT
            wait "$tick" 2>/dev/null || :
            break
        fi
        case "$rc" in 0) delay=60;; *) delay=120;; esac
    else
        delay=15
    fi
    [ "$stopping" -eq 0 ] || break
    sleep "$delay" &
    sleeper="$!"
    [ "$stopping" -eq 0 ] || kill "$sleeper" 2>/dev/null || :
    wait "$sleeper" || :
    if [ "$stopping" -ne 0 ]; then
        trap '' TERM INT
        wait "$sleeper" 2>/dev/null || :
        break
    fi
    sleeper=''
done
exit 0
