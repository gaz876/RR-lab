#!/bin/sh
# Local cache only. No curl or send.sh. Never installs/enables a service.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
[ "$(id -u)" = 0 ] || exit 2
here=/usr/libexec/rr-diagnostics-v3/lab/luci
. "$here/cache-policy.sh"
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
        /bin/sh "$here/cache-tick.sh" || rc=$?
        # Local failure backs off; busy, disabled, missing prerequisites are not retried immediately.
        case "$rc" in 0) delay=60;; *) delay=120;; esac
    else
        delay=15
    fi
    sleep "$delay" &
    sleeper="$!"
    wait "$sleeper" || :
    sleeper=''
done
