#!/bin/sh
# Manual refresh candidate; call only by trusted root supervisor, no concurrent
# manual use of anchor helper. Never modifies system time or starts diagnostics.
set -efu
[ "$#" -eq 0 ] && [ "$(id -u)" = 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
here=/usr/libexec/rr-diagnostics-v3/lab/update
conf=/etc/rr-update
p=/tmp/rr-update-protected
gid="$(id -g rrupdate)" || exit 3
[ "$gid" -gt 0 ] || exit 3
exists(){ [ -e "$1" ] || [ -L "$1" ]; }
allowed(){
    [ ! -L "$conf" ] && [ -d "$conf" ] && [ "$(stat -c '%u:%g:%a' "$conf")" = "0:$gid:750" ] || return 1
    ! exists "$conf/.enabled-next" && ! exists "$conf/.policy-value" || return 1
    m="$conf/enabled"
    [ ! -L "$m" ] && [ -f "$m" ] && [ "$(stat -c '%u:%g:%a:%h:%s' "$m")" = "0:$gid:640:1:2" ] || return 1
    [ "$(od -An -tx1 "$m" | tr -d ' \n')" = 310a ]
}
allowed || exit 2
[ ! -L /tmp ] && [ "$(stat -c '%u:%g:%a' /tmp)" = 0:0:1777 ] || exit 3
[ ! -L "$p" ] && [ -d "$p" ] && [ "$(stat -c '%u:%g:%a' "$p")" = 0:0:700 ] || exit 3
f="$conf/time.endpoint"
[ ! -L "$f" ] && [ -f "$f" ] && [ "$(stat -c '%u:%g:%a:%h' "$f")" = 0:0:600:1 ] || exit 3
[ "$(stat -c '%s' "$f")" -le 140 ] || exit 3
host="$(cat "$f")"
[ "$(stat -c '%s' "$f")" -eq "$(printf '%s\n' "$host" | wc -c)" ] || exit 3
printf '%s\n' "$host" | grep -Eq '^[a-z0-9][a-z0-9-]{0,62}\.[a-z0-9][a-z0-9-]{0,62}\.workers\.dev$' || exit 3
for f in rr-time-fetch rr-time-anchor.sh; do
    mode=644; [ "$f" != rr-time-fetch ] || mode=755
    [ ! -L "$here/$f" ] && [ -f "$here/$f" ] && [ "$(stat -c '%u:%g:%a:%h' "$here/$f")" = "0:0:$mode:1" ] || exit 3
done
mkdir -m 700 "$p/.time-cycle" 2>/dev/null || exit 6
cleanup(){
    # Only files from this exclusive run; leave ambiguous publication untouched.
    if [ "$owned" = 1 ] && ! exists "$p/.clock-next" && ! exists "$p/.time-lock"; then
        rm -f "$p/time.challenge" "$p/time.response" "$p/time.sig" "$p/time.body"
    fi
    rmdir "$p/.time-cycle" 2>/dev/null || :
}
owned=0
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
for f in time.challenge time.response time.sig time.body .clock-next .time-lock; do ! exists "$p/$f" || exit 6; done
owned=1
nonce="$(/bin/sh "$here/rr-time-anchor.sh" --challenge)" || exit 3
allowed || exit 2
(set -C; "$here/rr-time-fetch" "$host" "$nonce" >"$p/time.body") || exit 3
allowed || exit 2
[ "$(stat -c '%s' "$p/time.body")" -le 256 ] || exit 3
{
    IFS= read -r record && IFS= read -r comment && IFS= read -r sig || exit 3
    extra=""
    if IFS= read -r extra; then exit 3; fi
    [ -z "$extra" ] || exit 3
} <"$p/time.body"
[ "$comment" = 'untrusted comment: rr-time-v1' ] || exit 3
printf '%s\n' "$sig" | grep -Eq '^[A-Za-z0-9+/]{99}=$' || exit 3
[ "$(stat -c '%s' "$p/time.body")" -eq "$(printf '%s\n%s\n%s\n' "$record" "$comment" "$sig" | wc -c)" ] || exit 3
(set -C; printf '%s\n' "$record" >"$p/time.response"; printf '%s\n%s\n' "$comment" "$sig" >"$p/time.sig") || exit 3
allowed || exit 2
/bin/sh "$here/rr-time-anchor.sh" --accept
