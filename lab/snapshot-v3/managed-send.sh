#!/bin/sh
# Separate managed v3 candidate; not installed or scheduled.
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
unset CURL_CA_BUNDLE SSL_CERT_FILE SSL_CERT_DIR
umask 077
[ "$#" -eq 1 ] && [ "$1" = "--network" ] || exit 2
uid="$(id -u rrdiag)" || exit 2
gid="$(id -g rrdiag)" || exit 2
[ "$uid" -gt 0 ] && [ "$gid" -gt 0 ] || exit 2
[ "$(id -u)" = "$uid" ] && [ "$(id -g)" = "$gid" ] || exit 2
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
. "$here/../luci/cache-policy.sh"
rr_cloud_enabled || exit 2
[ "$group" = "$gid" ] || exit 2
for name in v3-endpoint v3-token; do
    file="/etc/rr-diagnostics/$name"
    [ ! -L "$file" ] && [ -f "$file" ] || exit 2
    [ "$(stat -c '%u:%g:%a:%h' "$file")" = "0:$gid:640:1" ] || exit 2
done
# Bound reads even on owner-provisioned files.
[ "$(stat -c '%s' /etc/rr-diagnostics/v3-endpoint)" -le 300 ] || exit 2
[ "$(stat -c '%s' /etc/rr-diagnostics/v3-token)" = 65 ] || exit 2
IFS= read -r endpoint < /etc/rr-diagnostics/v3-endpoint || exit 2
IFS= read -r token < /etc/rr-diagnostics/v3-token || exit 2
printf '%s\n' "$endpoint" | grep -Eq '^https://[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}/v3/telemetry$' || exit 2
[ "$(printf '%s' "$token" | wc -c)" -eq 64 ] || exit 2
case "$token" in *[!0123456789abcdef]*) exit 2;; esac
command -v timeout >/dev/null 2>&1 && command -v ucode >/dev/null 2>&1 || exit 3
dir="$(mktemp -d /tmp/rr-managed-v3.XXXXXX)" || exit 3
trap 'rm -rf "$dir"' EXIT
trap 'exit 1' HUP INT TERM
(ulimit -S -f 256 && ulimit -H -f 256 && ulimit -S -f 8 && timeout -s KILL 92 /bin/sh "$here/../luci/collect-unprivileged.sh") >"$dir/raw" 2>/dev/null || exit 3
[ "$(wc -c <"$dir/raw")" -le 2049 ] || exit 3
payload="$(timeout -s KILL 3 ucode "$here/../luci/publish.uc" <"$dir/raw" 2>/dev/null)" || exit 3
[ -n "$payload" ] && [ "$(printf '%s' "$payload" | wc -c)" -le 2048 ] || exit 3
# Recheck both permissions immediately before curl. An already-started request
# may finish; no claim of canceling it or of eliminating the check/exec race.
rr_cloud_enabled || exit 2
status="$(
  printf 'header = "Authorization: Bearer %s"\n' "$token" |
    curl -q --config - --proto '=https' --tlsv1.2 --noproxy '*' \
      --connect-timeout 5 --max-time 12 --max-filesize 1024 \
      --silent --output /dev/null --write-out '%{http_code}' \
      --header 'Content-Type: application/json' \
      --data-binary "$payload" --url "$endpoint" 2>/dev/null
)" || exit 4
unset token
case "$status" in
  200) exit 0;;
  401|403) exit 5;;
  429) exit 6;;
  *) exit 7;;
esac
