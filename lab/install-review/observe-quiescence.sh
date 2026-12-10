#!/bin/sh
# Inert read-only preflight, not installed or invoked by the updater.
# The separate owner-controlled supervisor must hold an installation gate.
set -efu
[ "$#" -eq 0 ] && [ "$(id -u)" = 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
here=/usr/libexec/rr-diagnostics-v3/lab/install-review
parser="$here/procd-state.uc"
[ ! -L "$here" ] && [ -d "$here" ] && [ "$(stat -c '%u:%g:%a' "$here")" = 0:0:755 ] || exit 3
[ ! -L "$parser" ] && [ -f "$parser" ] && [ "$(stat -c '%u:%g:%a:%h' "$parser")" = 0:0:644:1 ] || exit 3
[ ! -L /tmp ] && [ "$(stat -c '%u:%g:%a' /tmp)" = 0:0:1777 ] || exit 3
for dir in /tmp/rr-update-protected /tmp/rr-diagnostics-view; do
    [ ! -L "$dir" ] && [ -d "$dir" ] && [ "$(stat -c '%u:%g:%a' "$dir")" = 0:0:700 ] || exit 3
done
# Bound output before JSON parsing; root query only, no arbitrary names.
state(){
    name="$1"
    result="$( (ulimit -f 24; timeout -s KILL 2 ubus -t 1 call service list "{\"name\":\"$name\"}") )" || return 1
    [ "${#result}" -le 8192 ] || return 1
    printf '%s' "$result" | timeout -s KILL 2 ucode -- "$parser" "$name" || return 1
}
update="$(state rr-update)" || exit 3
diag="$(state rr-diagnostics-v3)" || exit 3
[ "$update" = absent ] && [ "$diag" = absent ] || exit 6
for lock in /tmp/rr-update-protected/.service-lock /tmp/rr-update-protected/.lock /tmp/rr-update-protected/.time-cycle /tmp/rr-update-protected/.time-lock /tmp/rr-diagnostics-view/.tick-lock; do
    [ ! -e "$lock" ] && [ ! -L "$lock" ] || exit 6
done
# Repeat both service observations; no absence claim on error.
[ "$(state rr-update)" = absent ] && [ "$(state rr-diagnostics-v3)" = absent ] || exit 6
printf '%s\n' '{"state":"observed_quiescent"}'
