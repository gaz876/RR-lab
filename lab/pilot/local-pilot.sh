#!/bin/sh
# Owner-run, local-only pilot for the verified inert r7 package.
# Not an installer. No service activation, cloud requests or network changes.
set -efu
[ "$#" -eq 1 ] && [ "$(id -u)" = 0 ] || exit 2
case "$1" in --check|--prepare-local|--sample) action="$1";; *) exit 2;; esac
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
base=/usr/libexec/rr-diagnostics-v3
here="$base/lab/luci"
conf=/etc/rr-diagnostics
cache=/tmp/rr-diagnostics-view
fail(){ printf '%s\n' "$1" >&2; exit 3; }
exists(){ [ -e "$1" ] || [ -L "$1" ]; }
dir(){ [ ! -L "$1" ] && [ -d "$1" ] && [ "$(stat -c '%u:%g:%a' "$1")" = "$2" ]; }
# Only these known vendor parents can use 0775. The checker itself is outside them.
vendor_parent(){
    [ ! -L "$1" ] && [ -d "$1" ] || return 1
    case "$(stat -c '%u:%g:%a' "$1")" in
        0:0:755) return 0;;
        0:0:775) ;;
        *) return 1;;
    esac
    case "$1" in /|/etc|/usr/libexec) ;; *) return 1;; esac
    for d in /usr /usr/sbin; do
        [ ! -L "$d" ] && [ -d "$d" ] && [ "$(stat -c '%u:%g:%a' "$d")" = 0:0:755 ] || return 1
    done
    checker=/usr/sbin/rr-vendor-parent
    [ ! -L "$checker" ] && [ -f "$checker" ] &&
      [ "$(stat -c '%u:%g:%a:%h' "$checker")" = 0:0:755:1 ] && "$checker" "$1"
}
file(){ [ ! -L "$1" ] && [ -f "$1" ] && [ "$(stat -c '%u:%g:%a:%h' "$1")" = "$2:1" ]; }
[ "$(uname -m)" = aarch64 ] || fail wrong_architecture
for cmd in stat timeout ucode ubus sha256sum mkdir chgrp chmod od tr wc; do command -v "$cmd" >/dev/null || fail "missing_$cmd"; done
if command -v opkg >/dev/null && ! command -v apk >/dev/null; then
    v="$(timeout -s KILL 3 opkg list-installed rr-diagnostics-v3)" || fail package_query_failed
    [ "$v" = 'rr-diagnostics-v3 - 0.1.0-r7' ] || fail wrong_package_version
    manager=opkg
elif command -v apk >/dev/null && ! command -v opkg >/dev/null; then
    v="$(timeout -s KILL 3 apk list -I rr-diagnostics-v3)" || fail package_query_failed
    printf '%s\n' "$v" | grep -Eq '^rr-diagnostics-v3-0\.1\.0-r7 aarch64_cortex-a53( [ -~]*)?$' || fail wrong_package_version
    manager=apk
else fail package_manager_unknown; fi
for p in / /usr /etc /usr/libexec "$base" "$base/lab" "$here"; do vendor_parent "$p" || fail unsafe_package_path; done
for p in unified-tick.sh cache-policy.sh publish.sh publish.uc history-append.sh history-append.uc; do file "$here/$p" 0:0:644 || fail unsafe_package_file; done
file "$here/drop-privileges" 0:0:755 || fail unsafe_package_file
. "$here/cache-policy.sh"
rr_ram_ready || fail unsafe_runtime_filesystem
dir /tmp 0:0:1777 || fail unsafe_tmp
! exists /etc/rr-install-in-progress || fail installation_blocked
uid="$(id -u rrdiag)" || fail rrdiag_account_required
gid="$(id -g rrdiag)" || fail rrdiag_group_required
[ "$uid" -gt 0 ] && [ "$gid" -gt 0 ] || fail unsafe_rrdiag_identity
# Existing accounts must be independently reviewed by owner before preparation.
for p in enabled v2-enabled .v3-policy-next .v3-cloud-next; do ! exists "$conf/$p" || fail existing_policy_conflict; done
for p in v3-active-probe-enabled .v3-active-probe-next; do ! exists "$conf/$p" || fail active_probe_requires_separate_review; done
local_policy(){
    dir "$conf" "0:$gid:750" &&
    file "$conf/v3-enabled" "0:$gid:640" &&
    file "$conf/v3-cloud-enabled" "0:$gid:640" &&
    [ "$(od -An -tx1 "$conf/v3-enabled" | tr -d ' \n')" = 310a ] &&
    [ "$(od -An -tx1 "$conf/v3-cloud-enabled" | tr -d ' \n')" = 300a ]
}
if exists "$conf"; then local_policy || fail existing_configuration_requires_review; conf_state=local_ready
else conf_state=absent; fi
if exists "$cache"; then dir "$cache" 0:0:700 || fail unsafe_cache; cache_state=ready
else cache_state=absent; fi
! exists "$cache/.tick-lock" || fail collection_in_progress
# Do not run even a local pilot alongside an active or registered RR service.
# The separate owner-run pilot assumes exclusive local administration.
for name in rr-update rr-diagnostics-v3 rr-diagnostics rr-diagnostics-v2; do
    result="$(timeout -s KILL 3 ubus -t 1 call service list "{\"name\":\"$name\"}")" || fail service_query_failed
    [ "$(printf '%s' "$result" | tr -d ' \t\r\n')" = '{}' ] || fail existing_rr_service
done
if [ "$action" = --check ]; then
    printf 'manager=%s package=r7 configuration=%s cache=%s\n' "$manager" "$conf_state" "$cache_state"
    exit 0
fi
if [ "$action" = --prepare-local ]; then
    if [ "$conf_state" = absent ]; then
        # Exclusive mkdir and no-clobber writes. Never repair an existing policy.
        mkdir -m 750 "$conf" || fail configuration_create_failed
        chgrp "$gid" "$conf" || fail configuration_requires_review
        for p in v3-enabled v3-cloud-enabled; do
            value=0; [ "$p" != v3-enabled ] || value=1
            (set -C; printf '%s\n' "$value" > "$conf/$p") || fail configuration_requires_review
            chgrp "$gid" "$conf/$p" && chmod 640 "$conf/$p" || fail configuration_requires_review
        done
        local_policy || fail configuration_requires_review
    fi
    if [ "$cache_state" = absent ]; then mkdir -m 700 "$cache" || fail cache_create_failed; fi
    dir "$cache" 0:0:700 || fail unsafe_cache
    printf '%s\n' local_pilot_prepared
    exit 0
fi
local_policy && dir "$cache" 0:0:700 || fail prepare_local_first
# Actual packaged collector retains its privilege drop, lock and validation.
# No --allow-cloud path is accepted by this wrapper.
timeout -s TERM 110 /bin/sh "$here/unified-tick.sh" --local-only || fail sample_failed
file "$cache/snapshot.json" 0:0:600 || fail sample_missing
size="$(wc -c < "$cache/snapshot.json")"
[ "$size" -gt 0 ] && [ "$size" -le 2049 ] || fail sample_invalid
printf '%s\n' local_sample_ready
