#!/bin/sh
# Passive candidate for the known Podkop listener layout, not process ownership.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
unknown='{"v":1,"dns_listener":"unknown","proxy_listener":"unknown"}'
for c in netstat timeout awk; do command -v "$c" >/dev/null 2>&1 || { printf '%s\n' "$unknown"; exit 0; }; done
dir="$(mktemp -d /tmp/rr-listeners.XXXXXX)" || exit 3
trap 'rm -rf "$dir"' EXIT
trap 'exit 1' HUP INT TERM
if (ulimit -S -f 128 && timeout -s KILL 3 netstat -ln) >"$dir/reply" 2>/dev/null &&
   [ "$(wc -c <"$dir/reply")" -le 65536 ]; then
    if value="$(awk '
      /^Proto[ \t]+Recv-Q[ \t]+Send-Q[ \t]+Local Address[ \t]+Foreign Address/ {header=1; seen=1; next}
      /^Active UNIX/ {header=0; next}
      header && $1=="tcp" && $6=="LISTEN" {
        if($4=="127.0.0.42:53")dt=1;
        if($4=="127.0.0.1:1602")pt=1;
      }
      header && $1=="udp" {
        if($4=="127.0.0.42:53")du=1;
        if($4=="127.0.0.1:1602")pu=1;
      }
      END {
        if(!seen)exit 1;
        printf "{\"v\":1,\"dns_listener\":\"%s\",\"proxy_listener\":\"%s\"}\n",
          (dt&&du?"tcp_udp":dt?"tcp_only":du?"udp_only":"not_observed"),
          (pt&&pu?"tcp_udp":pt?"tcp_only":pu?"udp_only":"not_observed");
      }
    ' "$dir/reply" 2>/dev/null)"; then printf '%s\n' "$value"; exit 0; fi
fi
printf '%s\n' "$unknown"
