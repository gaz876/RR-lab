#!/bin/sh
# Sequential single-snapshot loop. TERM drains one already launched tick, never loops.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
[ "$(id -u)" = 0 ] || exit 2
here=/usr/libexec/rr-diagnostics-v3/lab/luci
. "$here/cache-policy.sh"
cloud_wait=0
stopping=0
sleeper=''
request_stop(){
    stopping=1
    if [ -n "$sleeper" ]; then kill "$sleeper" 2>/dev/null || :; fi
}
trap request_stop TERM INT
while [ "$stopping" -eq 0 ]; do
    if rr_cache_enabled; then
        rc=0
        mode=--local-only
        [ "$cloud_wait" -gt 0 ] || mode=--allow-cloud
        [ "$stopping" -eq 0 ] || break
        # wait may return early on a trapped signal. Drain the actual child before exit.
        /bin/sh "$here/unified-tick.sh" "$mode" &
        tick="$!"
        wait "$tick" || rc=$?
        if [ "$stopping" -ne 0 ]; then
            trap '' TERM INT
            wait "$tick" 2>/dev/null || :
            break
        fi
        if [ "$mode" = "--allow-cloud" ]; then
            case "$rc" in 5|7) cloud_wait=15;; 8) cloud_wait=2;; esac
        elif [ "$cloud_wait" -gt 0 ]; then
            cloud_wait=$((cloud_wait-1))
        fi
        case "$rc" in 0|5|7|8) delay=60;; *) delay=120;; esac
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
