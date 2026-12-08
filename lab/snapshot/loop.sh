#!/bin/sh
# Sequential outbound telemetry only. No queue or incoming operations.
set -eu
umask 077
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
[ "$#" -eq 0 ] || exit 2
. /usr/libexec/rr-diagnostics-v2/lab/snapshot/delay.sh
delay=60
sleeper=''
stop_loop() {
    trap '' TERM INT
    if [ -n "$sleeper" ]; then
        kill "$sleeper" 2>/dev/null || :
        wait "$sleeper" 2>/dev/null || :
    fi
    exit 0
}
trap stop_loop TERM INT
while [ -f /etc/rr-diagnostics/v2-enabled ] && [ ! -e /etc/rr-diagnostics/enabled ]; do
    status=0
    /bin/sh /usr/libexec/rr-diagnostics-v2/lab/snapshot/send.sh || status="$?"
    delay="$(rr_delay "$status" "$delay")"
    [ -f /etc/rr-diagnostics/v2-enabled ] && [ ! -e /etc/rr-diagnostics/enabled ] || break
    sleep "$delay" &
    sleeper="$!"
    wait "$sleeper" || :
    sleeper=''
done
