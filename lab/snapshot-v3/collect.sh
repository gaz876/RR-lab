#!/bin/sh
# Manual --network stays passive; managed collection requires separate owner opt-in.
set -eu
case "${1-}:${2-}:$#" in
    --network::1) active=0;;
    --network:--active-local:2) active=1;;
    *) exit 2;;
esac
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
dir="$(mktemp -d /tmp/rr-snapshot-v3.XXXXXX)" || exit 3
trap 'rm -rf "$dir"' EXIT
trap 'exit 1' HUP INT TERM
command -v ucode >/dev/null 2>&1 && command -v timeout >/dev/null 2>&1 || exit 3
(ulimit -S -f 8 && timeout -s KILL 45 /bin/sh "$here/../snapshot/collect.sh") >"$dir/base" 2>/dev/null || exit 3
(ulimit -S -f 8 && timeout -s KILL 18 /bin/sh "$here/../network/collect.sh") >"$dir/passive" 2>/dev/null || : >"$dir/passive"
(ulimit -S -f 8 && timeout -s KILL 5 /bin/sh "$here/../network/listeners.sh") >"$dir/listeners" 2>/dev/null || : >"$dir/listeners"
if [ "$active" -eq 1 ]; then
    . "$here/../luci/cache-policy.sh"
    if rr_active_probe_enabled; then
        (ulimit -S -f 2 && timeout -s KILL 14 /bin/sh "$here/../network/probe.sh" --probe) >"$dir/active" 2>/dev/null || : >"$dir/active"
        # Revocation during a probe discards the new results.
        rr_active_probe_enabled || : >"$dir/active"
    fi
fi
timeout -s KILL 3 ucode "$here/encode.uc" "$dir/base" "$dir/passive" "$dir/listeners" "$dir/active" 2>/dev/null
