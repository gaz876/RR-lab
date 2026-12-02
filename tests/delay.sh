#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
. src/delay.sh
count=0
check() {
    got="$(rr_delay "$1" "$2")"
    [ "$got" = "$3" ] || { printf 'status=%s delay=%s expected=%s got=%s\n' "$1" "$2" "$3" "$got"; exit 1; }
    count=$((count + 1))
}
check 0 900 60
check 0 60 60
check 2 60 900
check 5 120 900
check 4 60 120
check 4 120 240
check 4 240 480
check 4 480 900
check 4 900 900
check 6 60 120
check 7 900 900
check 3 60 120
printf '%s delay policy tests passed\n' "$count"
