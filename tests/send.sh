#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
mkdir "$tmp/bin"
export RR_FIXTURE="$tmp"
export PATH="$tmp/bin:$PATH"
sed "s@/etc/rr-diagnostics/@$tmp/@g; s@/usr/libexec/rr-diagnostics/sample.sh@$tmp/bin/sample.sh@g" src/send.sh > "$tmp/send.sh"
cat > "$tmp/bin/sample.sh" <<'EOF'
#!/bin/sh
printf '%s\n' '{"v":1,"uptime_s":12,"mem_total_kib":100,"mem_available_kib":50,"load1_milli":10}'
EOF
cat > "$tmp/bin/curl" <<'EOF'
#!/bin/sh
set -eu
printf '%s\n' "$@" > "$RR_FIXTURE/args"
cat > "$RR_FIXTURE/stdin"
printf '%s' "$(cat "$RR_FIXTURE/status")"
[ "$(cat "$RR_FIXTURE/transport")" = ok ]
EOF
chmod +x "$tmp/bin/"*
token="$(printf '%064d' 0)"
printf '%s\n' 'https://example.invalid/v1/telemetry' > "$tmp/endpoint"
printf '%s\n' "$token" > "$tmp/token"
printf '%s\n' ok > "$tmp/transport"
expect() {
  result=0
  sh "$tmp/send.sh" || result="$?"
  [ "$result" = "$1" ] || { printf 'expected %s, got %s\n' "$1" "$result"; exit 1; }
}
for pair in '200 0' '401 5' '403 5' '429 6' '302 7' '503 7'; do
  set -- $pair
  printf '%s\n' "$1" > "$tmp/status"
  expect "$2"
done
if grep -Fq "$token" "$tmp/args"; then exit 1; fi
grep -Fxq "header = \"Authorization: Bearer $token\"" "$tmp/stdin"
grep -Fxq '=https' "$tmp/args"
grep -Fxq '12' "$tmp/args"
if grep -Fxq -- '--location' "$tmp/args"; then exit 1; fi
printf '%s\n' fail > "$tmp/transport"
expect 4
rm "$tmp/args"
printf '%s\n' 'http://example.invalid/v1/telemetry' > "$tmp/endpoint"
expect 2
[ ! -e "$tmp/args" ]
printf '%s\n' 'https://example.invalid/v1/telemetry' > "$tmp/endpoint"
printf '%s\n' 'invalid' > "$tmp/token"
expect 2
[ ! -e "$tmp/args" ]
rm "$tmp/token"
expect 2
[ ! -e "$tmp/args" ]
printf '%s\n' '10 offline transport cases passed'
