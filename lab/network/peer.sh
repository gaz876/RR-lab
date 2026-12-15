#!/bin/sh
# Manual-only TSMP candidate. One explicit IPv4 Tailnet peer; no discovery.
set -eu
[ "$#" -eq 2 ] && [ "$1" = "--probe" ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
peer="$2"
case "$peer" in ''|*[!0-9.]*) exit 2;; esac
command -v awk >/dev/null 2>&1 || exit 3
if ! awk -v ip="$peer" 'BEGIN {
    n=split(ip,a,"."); if(n!=4||length(ip)>15)exit 1;
    for(i=1;i<=4;i++)if(a[i]!~/^(0|[1-9][0-9]?[0-9]?)$/||a[i]+0>255)exit 1;
    if(a[1]!=100||a[2]<64||a[2]>127)exit 1;
}' </dev/null; then exit 2; fi
result=unknown
if command -v tailscale >/dev/null 2>&1 && command -v timeout >/dev/null 2>&1; then
    dir="$(mktemp -d /tmp/rr-peer.XXXXXX)" || exit 3
    trap 'rm -rf "$dir"' EXIT
    trap 'exit 1' HUP INT TERM
    rc=0
    (ulimit -S -f 8 && timeout -s KILL 5 tailscale ping --tsmp --until-direct=false --c=1 --timeout=2s "$peer") >"$dir/reply" 2>/dev/null || rc=$?
    if [ "$(wc -c <"$dir/reply")" -le 4096 ]; then
        # A local-address response can exit zero; require actual matching TSMP pong.
        if [ "$rc" -eq 0 ] && awk -v ip="$peer" '
            BEGIN{ok=0}
            NR==1 && /^pong from / {
                suffix=" (" ip ") via TSMP in ";
                p=index($0,suffix);
                if(p>10 && substr($0,p+length(suffix))~/^[0-9]+([.][0-9]+)?(ns|us|µs|ms|s)$/)ok=1;
            }
            END{exit !(NR==1 && ok)}
        ' "$dir/reply"; then result=reachable;
        elif [ "$rc" -eq 1 ] && awk -v ip="$peer" '
            NR==1 && $0=="ping \"" ip "\" timed out"{ok=1}
            END{exit !(NR==1 && ok)}
        ' "$dir/reply"; then result=no_reply;
        fi
    fi
fi
printf '{"v":1,"tailnet_peer":"%s"}\n' "$result"
