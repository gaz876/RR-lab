#!/bin/sh
# Read-only aggregate system metrics. No network or configuration writes.
set -eu
[ "$#" -eq 0 ] || exit 2
export LC_ALL=C
exec awk '
function number(s) { return s ~ /^[0-9]+([.][0-9]+)?$/ }
function integer(s) { return s ~ /^[0-9]+$/ }
FILENAME == ARGV[1] {
  if (FNR == 1 && number($1)) { uptime = int($1); have_u = 1 }
}
FILENAME == ARGV[2] {
  if (FNR == 1 && number($1)) { load = int($1 * 1000 + 0.5); have_l = 1 }
}
FILENAME == ARGV[3] {
  if ($1 == "MemTotal:" && integer($2) && $3 == "kB") { total = $2 + 0; have_t = 1 }
  if ($1 == "MemAvailable:" && integer($2) && $3 == "kB") { avail = $2 + 0; have_a = 1 }
}
END {
  if (!have_u || !have_l || !have_t || !have_a ||
      uptime > 4294967295 || load > 1000000 ||
      total < 1 || total > 16777216 || avail > total) exit 1
  printf "{\"v\":1,\"uptime_s\":%.0f,\"mem_total_kib\":%.0f,\"mem_available_kib\":%.0f,\"load1_milli\":%.0f}\n", uptime, total, avail, load
}' /proc/uptime /proc/loadavg /proc/meminfo
