#!/bin/sh
# Sequential single-snapshot loop candidate. No automatic installation/start.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
[ "$(id -u)" = 0 ] || exit 2
here=/usr/libexec/rr-diagnostics-v3/lab/luci
. "$here/cache-policy.sh"
cloud_wait=0
sleeper=''
stop_loop(){
    trap '' TERM INT
    if [ -n "$sleeper" ]; then kill "$sleeper" 2>/dev/null || :; wait "$sleeper" || :; fi
    exit 0
}
trap stop_loop TERM INT
while :; do
    if rr_cache_enabled; then
        rc=0
        mode=--local-only
        [ "$cloud_wait" -gt 0 ] || mode=--allow-cloud
        /bin/sh "$here/unified-tick.sh" "$mode" || rc=$?
        if [ "$mode" = "--allow-cloud" ]; then
            case "$rc" in 5|7) cloud_wait=15;; 8) cloud_wait=2;; esac
        elif [ "$cloud_wait" -gt 0 ]; then
            cloud_wait=$((cloud_wait-1))
        fi
        # Local failure backs off; busy, disabled, missing prerequisites are not retried immediately.
        case "$rc" in 0|5|7|8) delay=60;; *) delay=120;; esac
    else
        delay=15
    fi
    sleep "$delay" &
    sleeper="$!"
    wait "$sleeper" || :
    sleeper=''
done
