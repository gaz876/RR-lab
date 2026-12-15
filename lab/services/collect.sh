#!/bin/sh
# No procd list: it returns command arguments even without verbose mode.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
here="$(dirname "$0")"
mask=0
if [ -x "$here/rr-process-observe" ] && command -v timeout >/dev/null 2>&1; then
    value="$(timeout -s KILL 2 "$here/rr-process-observe" 2>/dev/null)" || value=0
    case "$value" in [0-9]|[12][0-9]|3[01]) mask="$value";; esac
fi
printf '{"v":3,"services":{"podkop":"unknown","sing-box":"unknown","tailscale":"unknown","dnsmasq":"unknown","zeroblock":"unknown","zapret2":"unknown","xray":"unknown"},"observed":%s}\n' "$mask"
