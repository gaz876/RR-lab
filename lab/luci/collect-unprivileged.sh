#!/bin/sh
# Fixed entry for privilege-dropped local cache collector. Never run as root.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
uid="$(id -u rrdiag)" || exit 3
gid="$(id -g rrdiag)" || exit 3
[ "$uid" -gt 0 ] && [ "$gid" -gt 0 ] || exit 3
[ "$(id -u)" = "$uid" ] && [ "$(id -g)" = "$gid" ] || exit 3
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
. "$here/cache-policy.sh"
rr_cache_enabled || exit 2
exec /bin/sh "$here/../snapshot-v3/collect.sh" --network --active-local
