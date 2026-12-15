#!/bin/sh
# Local owner-run activation of ONLY four read-only LuCI files from inert r4.
# No RPC restart, service start, policy change, network or package operation.
set -efu
[ "$#" -eq 1 ] && [ "$(id -u)" = 0 ] || exit 2
case "$1" in --check|--activate-readonly|--verify) action="$1";; *) exit 2;; esac
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
source=/usr/libexec/rr-diagnostics-v3/lab/luci/root
cache=/tmp/rr-diagnostics-view
conf=/etc/rr-diagnostics
fail(){ printf '%s\n' "$1" >&2; exit 3; }
exists(){ [ -e "$1" ] || [ -L "$1" ]; }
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
parents(){
    p="$1"
    while [ "$p" != / ]; do
        vendor_parent "$p" || return 1
        p="$(dirname "$p")"
    done
    vendor_parent /
}
regular(){ [ ! -L "$1" ] && [ -f "$1" ] && [ "$(stat -c '%u:%g:%a:%h' "$1")" = "0:0:$2:1" ]; }
for cmd in stat dirname cmp mktemp ln cp chmod rm wc od tr; do command -v "$cmd" >/dev/null || fail "missing_$cmd"; done
! exists /etc/rr-install-in-progress || fail installation_blocked
vendor_parent / && vendor_parent /etc || fail unsafe_parent
gid="$(id -g rrdiag)" || fail account_required
[ "$gid" -gt 0 ] || fail account_required
[ ! -L "$conf" ] && [ -d "$conf" ] && [ "$(stat -c '%u:%g:%a' "$conf")" = "0:$gid:750" ] || fail local_policy_required
for p in enabled v2-enabled .v3-policy-next .v3-cloud-next; do ! exists "$conf/$p" || fail existing_policy_conflict; done
for p in v3-enabled v3-cloud-enabled; do
    [ ! -L "$conf/$p" ] && [ -f "$conf/$p" ] && [ "$(stat -c '%u:%g:%a:%h:%s' "$conf/$p")" = "0:$gid:640:1:2" ] || fail local_policy_required
done
[ "$(od -An -tx1 "$conf/v3-enabled" | tr -d ' \n')" = 310a ] &&
[ "$(od -An -tx1 "$conf/v3-cloud-enabled" | tr -d ' \n')" = 300a ] || fail local_only_required
[ ! -L /tmp ] && [ "$(stat -c '%u:%g:%a' /tmp)" = 0:0:1777 ] || fail unsafe_tmp
[ ! -L "$cache" ] && [ -d "$cache" ] && [ "$(stat -c '%u:%g:%a' "$cache")" = 0:0:700 ] || fail sample_required
regular "$cache/snapshot.json" 600 || fail sample_required
n="$(wc -c < "$cache/snapshot.json")"
[ "$n" -gt 0 ] && [ "$n" -le 2049 ] || fail sample_required
paths(){
    printf '%s\n' \
        /usr/share/rpcd/ucode/rr.diagnostics \
        /usr/share/rpcd/acl.d/luci-app-rr-diagnostics.json \
        /usr/share/luci/menu.d/luci-app-rr-diagnostics.json \
        /www/luci-static/resources/view/status/rr-diagnostics.js
}
# All paths checked before first write. Never merge with existing destinations.
for dst in $(paths); do
    src="$source$dst"
    parents "$(dirname "$src")" && parents "$(dirname "$dst")" || fail unsafe_parent
    regular "$src" 644 || fail unsafe_source
    n="$(wc -c < "$src")"
    [ "$n" -gt 0 ] && [ "$n" -le 65536 ] || fail unsafe_source
    if [ "$action" = --verify ]; then
        regular "$dst" 644 && cmp -s "$src" "$dst" || fail activation_requires_review
    else
        ! exists "$dst" || fail destination_exists
    fi
done
case "$action" in
    --check) printf '%s\n' readonly_paths_available; exit 0;;
    --verify) printf '%s\n' readonly_files_verified; exit 0;;
esac
stage=''
trap '[ -z "$stage" ] || rm -f "$stage"' EXIT
trap 'exit 3' HUP INT TERM
for dst in $(paths); do
    src="$source$dst"
    ! exists /etc/rr-install-in-progress || fail installation_blocked
    ! exists "$dst" || fail destination_exists
    stage="$(mktemp "$(dirname "$dst")/.rr-pilot.XXXXXXXX")" || fail stage_failed
    cp "$src" "$stage" && chmod 644 "$stage" && regular "$stage" 644 && cmp -s "$src" "$stage" || fail stage_failed
    # Same-directory no-replace publication; unsupported filesystem refuses.
    ln "$stage" "$dst" || fail publication_failed
    rm -f "$stage" || fail activation_requires_review
    stage=''
    regular "$dst" 644 && cmp -s "$src" "$dst" || fail activation_requires_review
done
printf '%s\n' readonly_files_installed_rpc_reload_pending
