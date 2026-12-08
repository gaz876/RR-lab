#!/bin/sh
# Manual-only laboratory candidate. Explicit opt-in before any external traffic.
set -eu
[ "$#" -eq 1 ] && [ "$1" = "--probe" ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
unset CURL_CA_BUNDLE SSL_CERT_FILE SSL_CERT_DIR
here="$(dirname "$0")"
dns=unknown
https=unknown
if command -v ucode >/dev/null 2>&1 && command -v timeout >/dev/null 2>&1; then
    if value="$(timeout -s KILL 4 ucode "$here/dns.uc" --probe 2>/dev/null)"; then
        case "$value" in
            resolved|nxdomain|timeout|server_failure|refused|no_address|unknown) dns="$value";;
        esac
    fi
fi
# Independent router-origin TLS probe, no credentials, no response body or redirect.
if command -v curl >/dev/null 2>&1 && command -v timeout >/dev/null 2>&1; then
    rc=0
    code="$(timeout -s KILL 8 curl -q --silent --head --output /dev/null \
        --write-out '%{http_code}' --noproxy '*' --proto '=https' \
        --connect-timeout 3 --max-time 6 'https://example.com/' 2>/dev/null)" || rc=$?
    case "$rc:$code" in
        0:2[0-9][0-9]) https=http_ok;;
        0:[345][0-9][0-9]) https=http_response;;
        6:*) https=dns_failure;;
        7:*) https=connect_failure;;
        28:*) https=timeout;;
        35:*|51:*|60:*) https=tls_failure;;
    esac
fi
printf '{"v":1,"dns_a":"%s","https":"%s"}\n' "$dns" "$https"
