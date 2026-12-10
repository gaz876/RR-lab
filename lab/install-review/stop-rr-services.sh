#!/bin/sh
# Fixed independent stop adapter. Called only by reviewed drain candidate.
# Not installed or invoked automatically. A failure leaves gate and journal.
set -efu
[ "$#" -eq 1 ] && [ "$(id -u)" = 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
token="$1"
[ "${#token}" -eq 64 ] || exit 2
case "$token" in *[!0-9a-f]*) exit 2;; esac
here=/usr/libexec/rr-install-supervisor
for dir in /usr /usr/libexec "$here" /etc /etc/init.d; do
    [ ! -L "$dir" ] && [ -d "$dir" ] && [ "$(stat -c '%u:%g:%a' "$dir")" = 0:0:755 ] || exit 3
done
for file in rr-install-gate rr-install-journal; do
    [ ! -L "$here/$file" ] && [ -f "$here/$file" ] && [ "$(stat -c '%u:%g:%a:%h' "$here/$file")" = 0:0:755:1 ] || exit 3
done
"$here/rr-install-gate" --check "$token" || exit 3
state="$("$here/rr-install-journal" --status "$token")" || exit 3
case "$state" in
    'prepared 0 0') update=0; diag=0;;
    'prepared 0 1') update=0; diag=1;;
    'prepared 1 0') update=1; diag=0;;
    'prepared 1 1') update=1; diag=1;;
    *) exit 3;;
esac
# Validate both requested init paths before any action. Exact known service
# templates must be provisioned by owner; this checks metadata, not signatures.
for name in rr-update rr-diagnostics-v3; do
    file="/etc/init.d/$name"
    [ ! -L "$file" ] && [ -f "$file" ] && [ "$(stat -c '%u:%g:%a:%h' "$file")" = 0:0:755:1 ] || exit 3
done
# Record durable stop intent BEFORE the first service operation. No retry if interrupted.
"$here/rr-install-journal" --advance "$token" stop_started || exit 3
# Only previously running services; fixed stop order. A successful return
# is not proof of process exit. Native caller holds both group descriptors.
if [ "$update" = 1 ]; then
    timeout -s KILL 10 /etc/init.d/rr-update stop >/dev/null 2>&1 || exit 3
fi
"$here/rr-install-gate" --check "$token" || exit 3
if [ "$diag" = 1 ]; then
    timeout -s KILL 10 /etc/init.d/rr-diagnostics-v3 stop >/dev/null 2>&1 || exit 3
fi
"$here/rr-install-gate" --check "$token" || exit 3
