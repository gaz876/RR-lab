#!/bin/sh
# Passive, local-only lab candidate. No active DNS/HTTP/ping or configuration changes.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
parser="$(dirname "$0")/status.uc"
dir="$(mktemp -d /tmp/rr-net.XXXXXX)" || exit 1
trap 'rm -rf "$dir"' EXIT
trap 'exit 1' HUP INT TERM
state() {
    kind="$1"
    shift
    value=unknown
    if [ -r "$parser" ] && command -v timeout >/dev/null 2>&1 &&
        command -v ucode >/dev/null 2>&1 && command -v "$1" >/dev/null 2>&1; then
        rc=0
        (ulimit -S -f 128 && timeout -s KILL 3 "$@") >"$dir/reply" 2>/dev/null || rc=$?
        if [ "$kind" = wan ]; then
            # libubus statuses. An object absent OR hidden from rrdiag can both
            # report NOT_FOUND. This is not a WAN-down verdict.
            case "$rc" in 4) value=not_visible;; 6) value=denied;; esac
        fi
        if [ "$rc" -eq 0 ] &&
            [ "$(wc -c <"$dir/reply")" -le 65536 ]; then
            if result="$(timeout -s KILL 2 ucode "$parser" "$kind" "$dir/reply" 2>/dev/null)"; then
                case "$kind:$result" in
                    wan:up|wan:down|wan:pending|wan:unavailable|wan:invalid_reply|tailscale:running|tailscale:starting|tailscale:needs_login|tailscale:needs_approval|tailscale:stopped|tailscale:no_state) value="$result";;
                esac
            fi
        fi
        rm -f "$dir/reply"
    fi
    printf '%s' "$value"
}
wan="$(state wan ubus -t 2 call network.interface.wan status)"
wan6="$(state wan ubus -t 2 call network.interface.wan6 status)"
# Explicitly suppress peer listing. May fail on older CLI or non-root permissions.
ts="$(state tailscale tailscale status --json --peers=false)"
printf '{"v":1,"wan":"%s","wan6":"%s","tailscale_backend":"%s","dns":"not_tested","internet":"not_tested","tailnet_peer":"not_tested","client_vpn":"not_tested"}\n' "$wan" "$wan6" "$ts"
