#!/bin/sh
# Exact object visibility only. No raw interface details, LocalAPI or procd replies.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
dir="$(mktemp -d /tmp/rr-net.XXXXXX)" || exit 1
trap 'rm -rf "$dir"' EXIT
trap 'exit 1' HUP INT TERM
state() {
    object="network.interface.$1"
    if ! command -v timeout >/dev/null 2>&1 || ! command -v ubus >/dev/null 2>&1; then
        printf unknown
        return
    fi
    rc=0
    (ulimit -S -f 1 && timeout -k 1 -s TERM 3 ubus -S -t 2 list "$object") >"$dir/reply" 2>/dev/null || rc=$?
    # Lookup returns +status; invoke diagnostics on vendor use -status.
    case "$rc" in
      0)
        if [ "$(wc -c <"$dir/reply")" -eq 0 ]; then printf not_visible
        elif [ "$(wc -c <"$dir/reply")" -eq "$((${#object} + 1))" ] &&
             [ "$(cat "$dir/reply")" = "$object" ]; then printf object_visible
        else printf invalid_reply; fi;;
      4|252) printf not_visible;;
      6|250) printf denied;;
      7|249|124) printf timed_out;;
      *) printf unknown;;
    esac
}
wan="$(state wan)"
wan6="$(state wan6)"
printf '{"v":1,"wan":"%s","wan6":"%s","tailscale_backend":"unknown","dns":"not_tested","internet":"not_tested","tailnet_peer":"not_tested","client_vpn":"not_tested"}\n' "$wan" "$wan6"
