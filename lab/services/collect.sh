#!/bin/sh
# Read-only laboratory candidate, not installed or scheduled.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
parser="$(dirname "$0")/status.uc"
dir="$(mktemp -d /tmp/rr-services.XXXXXX)" || exit 1
trap 'rm -rf "$dir"' EXIT
trap 'exit 1' HUP INT TERM
first=1
printf '{"v":2,"services":{'
for name in podkop sing-box tailscale dnsmasq zeroblock zapret2 xray; do
    state=unknown
    if [ -r "$parser" ] && command -v ubus >/dev/null 2>&1 &&
        command -v ucode >/dev/null 2>&1 && command -v timeout >/dev/null 2>&1; then
        # Both the fixed query and the parser are bounded. Never emit raw replies.
        rc=0
        (ulimit -S -f 128 && timeout -s KILL 2 ubus -t 1 call service list "{\"name\":\"$name\"}") >"$dir/reply" 2>/dev/null || rc=$?
        if [ "$rc" -eq 6 ]; then state=denied; fi
        if [ "$rc" -eq 0 ] &&
            [ "$(wc -c <"$dir/reply")" -le 65536 ]; then
            if value="$(timeout -s KILL 1 ucode "$parser" "$name" <"$dir/reply" 2>/dev/null)"; then
                case "$value" in
                    not_registered|no_instances|running|stopped|partial|invalid_reply) state="$value";;
                esac
            fi
        fi
        rm -f "$dir/reply"
    fi
    [ "$first" -eq 1 ] || printf ','
    first=0
    printf '"%s":"%s"' "$name" "$state"
done
printf '}}\n'
