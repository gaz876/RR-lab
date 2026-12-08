#!/bin/sh
# Isolated v3 manual laboratory sender. Not packaged, scheduled or activated.
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
unset CURL_CA_BUNDLE SSL_CERT_FILE SSL_CERT_DIR
umask 077
[ "$#" -eq 1 ] && [ "$1" = "--network" ] || exit 2
[ -r /etc/rr-diagnostics/v3-endpoint ] && [ -r /etc/rr-diagnostics/v3-token ] || exit 2
IFS= read -r endpoint < /etc/rr-diagnostics/v3-endpoint || exit 2
IFS= read -r token < /etc/rr-diagnostics/v3-token || exit 2
printf '%s\n' "$endpoint" | grep -Eq '^https://[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}/v3/telemetry$' || exit 2
[ "$(printf '%s' "$token" | wc -c)" -eq 64 ] || exit 2
case "$token" in *[!0123456789abcdef]*) exit 2;; esac
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
payload="$(/bin/sh "$here/collect.sh" --network)" || exit 3
[ -n "$payload" ] && [ "$(printf '%s' "$payload" | wc -c)" -le 2048 ] || exit 3
# Keep the token out of arguments and environment. Do not follow redirects
# or interpret the response. Ignore user curlrc and proxy environment.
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
