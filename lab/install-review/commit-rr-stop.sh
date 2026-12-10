#!/bin/sh
# Called only by held-FD drain candidate after successful observation.
# Not an independent authorization to advance or run a package manager.
set -efu
[ "$#" -eq 1 ] && [ "$(id -u)" = 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
token="$1"
[ "${#token}" -eq 64 ] || exit 2
case "$token" in *[!0-9a-f]*) exit 2;; esac
here=/usr/libexec/rr-install-supervisor
for dir in /usr /usr/libexec "$here"; do
    [ ! -L "$dir" ] && [ -d "$dir" ] && [ "$(stat -c '%u:%g:%a' "$dir")" = 0:0:755 ] || exit 3
done
for file in rr-install-gate rr-install-journal; do
    [ ! -L "$here/$file" ] && [ -f "$here/$file" ] && [ "$(stat -c '%u:%g:%a:%h' "$here/$file")" = 0:0:755:1 ] || exit 3
done
"$here/rr-install-gate" --check "$token" || exit 3
state="$("$here/rr-install-journal" --status "$token")" || exit 3
case "$state" in 'stop_started 0 0'|'stop_started 0 1'|'stop_started 1 0'|'stop_started 1 1');; *) exit 3;; esac
"$here/rr-install-journal" --advance "$token" services_stopped || exit 3
