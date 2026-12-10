#!/bin/sh
# Offline trust-boundary candidate. No network, no system clock writes.
# Trusted root caller supplies the bounded response/signature in fixed files.
set -efu
[ "$#" -eq 1 ] && [ "$(id -u)" = 0 ] || exit 2
case "$1" in --challenge|--accept);; *) exit 2;; esac
action="$1"
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
conf=/etc/rr-update
p=/tmp/rr-update-protected
[ ! -L "$conf" ] && [ -d "$conf" ] && [ "$(stat -c '%u:%a' "$conf")" = 0:750 ] || exit 3
[ ! -L /tmp ] && [ "$(stat -c '%u:%g:%a' /tmp)" = 0:0:1777 ] || exit 3
[ ! -L "$p" ] && [ -d "$p" ] && [ "$(stat -c '%u:%g:%a' "$p")" = 0:0:700 ] || exit 3
exists(){ [ -e "$1" ] || [ -L "$1" ]; }
rootfile(){
    [ ! -L "$1" ] && [ -f "$1" ] && [ "$(stat -c '%u:%g:%a:%h' "$1")" = 0:0:600:1 ] || return 1
    n="$(stat -c '%s' "$1")"; [ "$n" -gt 0 ] && [ "$n" -le "$2" ]
}
# Separate owner-provisioned time public key; never fetched with response.
rootfile "$conf/time.pub" 512 || exit 3
mkdir -m 700 "$p/.time-lock" 2>/dev/null || exit 6
trap 'rmdir "$p/.time-lock" 2>/dev/null || :' EXIT
trap 'exit 1' HUP INT TERM
boot="$(cat /proc/sys/kernel/random/boot_id)"
printf '%s\n' "$boot" | grep -Eq '^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$' || exit 3
uptime_s(){
    read -r up rest </proc/uptime
    up="${up%%.*}"
    printf '%s\n' "$up" | grep -Eq '^(0|[1-9][0-9]{0,8})$' || return 1
    printf '%s\n' "$up"
}
up="$(uptime_s)" || exit 3
if [ "$action" = --challenge ]; then
    for f in time.challenge time.response time.sig .clock-next; do ! exists "$p/$f" || exit 6; done
    nonce="$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')"
    printf '%s\n' "$nonce" | grep -Eq '^[a-f0-9]{64}$' || exit 3
    (set -C; printf '%s %s %s\n' "$boot" "$up" "$nonce" >"$p/time.challenge") || exit 3
    printf '%s\n' "$nonce"
    exit 0
fi
rootfile "$p/time.challenge" 128 && rootfile "$p/time.response" 128 && rootfile "$p/time.sig" 512 || exit 3
! exists "$p/.clock-next" || exit 6
challenge="$(cat "$p/time.challenge")"
set -- $challenge
[ "$#" -eq 3 ] && [ "$challenge" = "$*" ] && [ "$1" = "$boot" ] || exit 3
[ "$(wc -c <"$p/time.challenge")" -eq "$(printf '%s\n' "$challenge" | wc -c)" ] || exit 3
printf '%s\n' "$2" | grep -Eq '^(0|[1-9][0-9]{0,8})$' || exit 3
printf '%s\n' "$3" | grep -Eq '^[a-f0-9]{64}$' || exit 3
started="$2"; nonce="$3"
# Signed canonical record: domain separator, nonce, UTC Unix seconds.
timeout -s KILL 2 usign -V -q -p "$conf/time.pub" -m "$p/time.response" -x "$p/time.sig" >/dev/null 2>&1 || exit 3
record="$(cat "$p/time.response")"
set -- $record
[ "$#" -eq 3 ] && [ "$record" = "$*" ] && [ "$1" = rr-time-v1 ] && [ "$2" = "$nonce" ] || exit 3
[ "$(wc -c <"$p/time.response")" -eq "$(printf '%s\n' "$record" | wc -c)" ] || exit 3
printf '%s\n' "$3" | grep -Eq '^[1-4][0-9]{9}$' || exit 3
epoch="$3"
[ "$epoch" -ge 1700000000 ] && [ "$epoch" -le 4102444800 ] || exit 3
up="$(uptime_s)" || exit 3
[ "$up" -ge "$started" ] && [ "$((up-started))" -le 2 ] || exit 3
now="$(date +%s)"
printf '%s\n' "$now" | grep -Eq '^[1-4][0-9]{9}$' || exit 3
diff=$((now-epoch))
[ "$diff" -ge -2 ] && [ "$diff" -le 3 ] || exit 3
# Consume before publication, no automatic cleanup of failed/ambiguous inputs.
# /tmp is volatile; no fsync/persistent clock writes.
(set -C; printf '%s %s %s\n' "$boot" "$epoch" "$up" >"$p/.clock-next") || exit 3
rm "$p/time.challenge" "$p/time.response" "$p/time.sig" || exit 3
# Refuse unsafe existing anchor; never follow its symlink.
if exists "$p/clock"; then rootfile "$p/clock" 128 || exit 3; fi
mv -f "$p/.clock-next" "$p/clock" || exit 3
printf '%s\n' '{"state":"anchor_accepted"}'
