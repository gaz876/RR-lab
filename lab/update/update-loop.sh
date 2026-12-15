#!/bin/sh
# Separate sequential update scheduler. Never starts diagnostics or installer.
set -efu
exit 2 # RR_R7_NAND: no automatic update staging
[ "$#" -eq 0 ] && [ "$(id -u)" = 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
[ ! -e /etc/rr-install-in-progress ] && [ ! -L /etc/rr-install-in-progress ] || exit 6
here=/usr/libexec/rr-diagnostics-v3/lab/update
protected=/tmp/rr-update-protected
[ ! -L /tmp ] && [ "$(stat -c '%u:%a' /tmp)" = 0:1777 ] || exit 3
[ ! -L "$protected" ] && [ -d "$protected" ] && [ "$(stat -c '%u:%g:%a' "$protected")" = 0:0:700 ] || exit 3
mkdir -m 700 "$protected/.service-lock" 2>/dev/null || exit 6
trap 'rmdir "$protected/.service-lock" 2>/dev/null || :' EXIT
stopping=0
sleeper=''
stop(){ stopping=1; if [ -n "$sleeper" ]; then kill "$sleeper" 2>/dev/null || :; fi; }
trap stop TERM INT
while [ "$stopping" -eq 0 ]; do
    [ ! -e /etc/rr-install-in-progress ] && [ ! -L /etc/rr-install-in-progress ] || break
    /bin/sh "$here/update-tick.sh" >/dev/null 2>&1 &
    pid=$!
    rc=0
    wait "$pid" || rc=$?
    if [ "$stopping" -ne 0 ]; then
        trap '' TERM INT
        wait "$pid" 2>/dev/null || :
        break
    fi
    # Lab cadence: no tight polling, even on failure. No persistent writes per tick.
    case "$rc" in 0) delay=3600;; 2) delay=60;; 6) delay=3600;; *) delay=900;; esac
    [ "$stopping" -eq 0 ] || break
    sleep "$delay" &
    sleeper=$!
    [ "$stopping" -eq 0 ] || kill "$sleeper" 2>/dev/null || :
    wait "$sleeper" || :
    if [ "$stopping" -ne 0 ]; then
        trap '' TERM INT
        wait "$sleeper" 2>/dev/null || :
        break
    fi
    sleeper=''
done
