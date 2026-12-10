#!/bin/sh
# Manual candidate only. Trusted local arguments, no RPC, scheduler or installation.
# Candidate is volatile/untrusted by installer until independent durable acceptance.
set -efu
[ "$#" -eq 11 ] && [ "$1" = "--acquire" ] || exit 2
shift
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
uid="$(id -u rrupdate)" || exit 2
gid="$(id -g rrupdate)" || exit 2
[ "$uid" -gt 0 ] && [ "$gid" -gt 0 ] && [ "$(id -u)" = "$uid" ] && [ "$(id -g)" = "$gid" ] || exit 2
here="$(CDPATH= cd -- "$(dirname "$0")" && pwd)"
conf=/etc/rr-update
work=/tmp/rr-update-work
source="$work/.incoming"
# Independent update permission, never tied to diagnostic/cloud permission.
allowed() {
    [ ! -L "$conf" ] && [ -d "$conf" ] && [ "$(stat -c '%u:%g:%a' "$conf")" = "0:$gid:750" ] || return 1
    [ ! -e "$conf/.enabled-next" ] && [ ! -L "$conf/.enabled-next" ] || return 1
    [ ! -e "$conf/.policy-value" ] && [ ! -L "$conf/.policy-value" ] || return 1
    m="$conf/enabled"
    [ ! -L "$m" ] && [ -f "$m" ] && [ "$(stat -c '%u:%g:%a:%h:%s' "$m")" = "0:$gid:640:1:2" ] || return 1
    [ "$(od -An -tx1 "$m" | tr -d ' \n')" = 310a ]
}
# Positional arguments 1..9 local facts, 10 clock-trust label.
fw="$1";floor="$7"
case "$fw:$2:$5" in 3.12.4:24.10.8:opkg|4.6.4:25.12.6:apk);; *) exit 2;; esac
[ "${10}" = trusted-clock ] || exit 2
[ "$3" = mediatek/filogic ] && [ "$4" = aarch64_cortex-a53 ] || exit 2
for c in stat od tr timeout ucode sha256sum wc mv rm rmdir mkdir; do command -v "$c" >/dev/null 2>&1 || exit 3; done
allowed || exit 2
[ ! -L /tmp ] && [ "$(stat -c '%u:%a' /tmp)" = "0:1777" ] || exit 3
[ ! -L "$work" ] && [ -d "$work" ] && [ "$(stat -c '%u:%g:%a' "$work")" = "$uid:$gid:700" ] || exit 3
[ ! -L "$here/rr-fetch" ] && [ -f "$here/rr-fetch" ] && [ "$(stat -c '%u:%a:%h' "$here/rr-fetch")" = "0:755:1" ] || exit 3
[ ! -e "$work/candidate" ] && [ ! -L "$work/candidate" ] || exit 6
mkdir -m 700 "$source" 2>/dev/null || exit 6
cleanup() {
    # Delete only fixed files in our exclusive incoming directory; no recursive walk.
    for n in release.json manifest.txt manifest.sig selection.json package.bin; do rm -f "$source/$n"; done
    rmdir "$source" 2>/dev/null || :
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
download() {
    allowed || return 2
    # Native stream bound plus outer deadline. On failure partial output is discarded.
    (ulimit -f 4096; timeout -s KILL 28 "$here/rr-fetch" "$@") 2>/dev/null
}
download --latest >"$source/release.json" || exit 3
plan="$(timeout -s KILL 3 ucode -- "$here/discover.uc" --plan "$fw" "$floor" <"$source/release.json" 2>/dev/null)" || exit 3
# Generated plan contains numeric IDs/sizes and one strictly validated basename.
IFS=' ' read -r sequence mid msize sid ssize pid psize pname <<EOF
$plan
EOF
[ -n "$pname" ] || exit 3
download --asset "$mid" "$msize" >"$source/manifest.txt" || exit 3
download --asset "$sid" "$ssize" >"$source/manifest.sig" || exit 3
allowed || exit 2
# Insert release sequence before trusted clock label without eval.
verify_local() {
    clock="${10}"
    set -- "$1" "$2" "$3" "$4" "$5" "$6" "$7" "$8" "$9" "$sequence" "$clock"
    /bin/sh "$here/verify-manifest.sh" --verify "$@"
}
verify_local "$@" >"$source/selection.json" || exit 3
digest="$(timeout -s KILL 3 ucode -- "$here/discover.uc" --bind "$fw" "$sequence" "$psize" "$pname" <"$source/selection.json" 2>/dev/null)" || exit 3
download --asset "$pid" "$psize" >"$source/package.bin" || exit 3
[ "$(wc -c <"$source/package.bin")" -eq "$psize" ] || exit 3
hash="$(timeout -s KILL 5 sha256sum "$source/package.bin")" || exit 3
[ "${hash%% *}" = "$digest" ] || exit 3
allowed || exit 2
# Only a verified VOLATILE candidate, not a durable floor commit or install permission.
# Caller must reverify with current trusted clock/profile/floor before promotion.
rm -f "$source/release.json" "$source/selection.json"
[ ! -e "$work/candidate" ] && [ ! -L "$work/candidate" ] || exit 6
mv "$source" "$work/candidate" || exit 3
trap - EXIT
printf '%s\n' '{"state":"candidate_verified"}'
