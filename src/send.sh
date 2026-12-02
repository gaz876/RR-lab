#!/bin/sh
# One-shot outbound telemetry. No incoming commands, no config writes.
set -eu
export LC_ALL=C
umask 077
[ "$#" -eq 0 ] || exit 2
[ -r /etc/rr-diagnostics/endpoint ] && [ -r /etc/rr-diagnostics/token ] || exit 2
IFS= read -r endpoint < /etc/rr-diagnostics/endpoint || exit 2
IFS= read -r token < /etc/rr-diagnostics/token || exit 2
printf '%s\n' "$endpoint" | grep -Eq '^https://[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}/v1/telemetry$' || exit 2
[ "$(printf '%s' "$token" | wc -c)" -eq 64 ] || exit 2
case "$token" in *[!0123456789abcdef]*) exit 2;; esac
payload="$(/usr/libexec/rr-diagnostics/sample.sh)" || exit 3
[ -n "$payload" ] && [ "$(printf '%s' "$payload" | wc -c)" -le 1024 ] || exit 3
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
