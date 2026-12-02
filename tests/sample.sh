#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
sed 's@/proc/uptime /proc/loadavg /proc/meminfo@"$1" "$2" "$3"@; /"\$#" -eq 0/d' src/sample.sh > "$tmp/sample.sh"
fixture() {
  printf '%s\n' "$1" > "$tmp/uptime"
  printf '%s\n' "$2" > "$tmp/loadavg"
  printf '%b\n' "$3" > "$tmp/meminfo"
}
run() { "$1" "$tmp/sample.sh" "$tmp/uptime" "$tmp/loadavg" "$tmp/meminfo"; }
test_shell() {
  shell="$1"
  fixture '123.45 30.0' '0.25 0.20 0.10 1/100 1' 'MemTotal: 512000 kB\nMemAvailable: 240000 kB'
  [ "$(run "$shell")" = '{"v":1,"uptime_s":123,"mem_total_kib":512000,"mem_available_kib":240000,"load1_milli":250}' ]
  fixture '0.00 0.00' '0.00 0.00 0.00' 'MemTotal: 1 kB\nMemAvailable: 0 kB'
  [ "$(run "$shell")" = '{"v":1,"uptime_s":0,"mem_total_kib":1,"mem_available_kib":0,"load1_milli":0}' ]
  fixture '123.00 30.0' '0.25 0.20 0.10' 'MemTotal: 1 kB\nMemAvailable: 2 kB'
  if run "$shell" > "$tmp/out"; then exit 1; fi
  [ ! -s "$tmp/out" ]
  fixture '123.00 30.0' '0.25 0.20 0.10' 'MemTotal: 1 kB'
  if run "$shell" > "$tmp/out"; then exit 1; fi
  [ ! -s "$tmp/out" ]
  fixture '-1.00 30.0' '0.25 0.20 0.10' 'MemTotal: 1 kB\nMemAvailable: 0 kB'
  if run "$shell" > "$tmp/out"; then exit 1; fi
  [ ! -s "$tmp/out" ]
  fixture '123.00 30.0' '1001.00 0.20 0.10' 'MemTotal: 1 kB\nMemAvailable: 0 kB'
  if run "$shell" > "$tmp/out"; then exit 1; fi
  [ ! -s "$tmp/out" ]
  printf '%s\n' "$shell: 6 fixture tests passed"
}
test_shell sh
if command -v bash >/dev/null 2>&1; then test_shell bash; fi
