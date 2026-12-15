#!/bin/sh
# Sourced only. Fixed local policy, no writes. A missing/invalid marker fails closed.
# f_type, not the name of the directory. Reject swap to storage; only
# kernel zram with an explicitly unbacked device is accepted.
rr_tmpfs() {
    [ ! -L "$1" ] && [ -d "$1" ] &&
      [ "$(stat -f -c '%t' "$1" 2>/dev/null)" = 1021994 ]
}
rr_ram_ready() {
    rr_tmpfs /tmp || return 1
    if [ -e /tmp/rr-diagnostics-view ] || [ -L /tmp/rr-diagnostics-view ]; then
        rr_tmpfs /tmp/rr-diagnostics-view || return 1
    fi
    # Bound orphaned scratch after SIGKILL/abrupt service stop. A single
    # serialized tick needs fewer than eight slots. No automatic deletion
    # of paths in a shared sticky directory; exhaustion pauses the pilot.
    (
        set +f
        n=0
        for p in /tmp/rr-snapshot.* /tmp/rr-snapshot-v3.* /tmp/rr-inventory.* /tmp/rr-services.* \
                 /tmp/rr-net.* /tmp/rr-listeners.* /tmp/rr-probe.* /tmp/rr-managed-v3.*; do
            [ -e "$p" ] || [ -L "$p" ] || continue
            n=$((n + 1))
            [ "$n" -lt 8 ] || exit 1
        done
    ) || return 1
    [ -r /proc/swaps ] || return 1
    (
        IFS= read -r rr_swap_header || exit 1
        case "$rr_swap_header" in Filename*) ;; *) exit 1;; esac
        while read -r rr_swap rr_rest; do
            case "$rr_swap" in /dev/zram[0-9]*) ;; *) exit 1;; esac
            rr_n="${rr_swap#/dev/zram}"
            case "$rr_n" in ''|*[!0-9]*) exit 1;; esac
            # Missing/unknown writeback state fails closed.
            IFS= read -r rr_back < "/sys/block/zram$rr_n/backing_dev" 2>/dev/null || exit 1
            [ "$rr_back" = none ] || exit 1
        done
    ) </proc/swaps
}

rr_cache_enabled() {
    rr_ram_ready || return 1
    [ ! -e /etc/rr-install-in-progress ] && [ ! -L /etc/rr-install-in-progress ] || return 1
    [ ! -L /etc/rr-diagnostics ] && [ -d /etc/rr-diagnostics ] || return 1
    [ "$(stat -c '%u:%a' /etc/rr-diagnostics 2>/dev/null)" = "0:750" ] || return 1
    # Interrupted/in-progress policy update fails closed.
    [ ! -e /etc/rr-diagnostics/.v3-policy-next ] && [ ! -L /etc/rr-diagnostics/.v3-policy-next ] || return 1
    # Never run the v3 lifecycle alongside a configured v1/v2 sender.
    for old in /etc/rr-diagnostics/enabled /etc/rr-diagnostics/v2-enabled; do
        [ ! -e "$old" ] && [ ! -L "$old" ] || return 1
    done
    marker=/etc/rr-diagnostics/v3-enabled
    [ ! -L "$marker" ] && [ -f "$marker" ] || return 1
    group="$(stat -c '%g' /etc/rr-diagnostics 2>/dev/null)" || return 1
    [ "$group" -gt 0 ] || return 1
    [ "$(stat -c '%u:%g:%a:%h:%s' "$marker" 2>/dev/null)" = "0:$group:640:1:2" ] || return 1
    [ "$(cat "$marker" 2>/dev/null)" = 1 ] || return 1
}

# Separate persistent cloud consent. Both local and cloud permission required.
rr_cloud_enabled() {
    rr_cache_enabled || return 1
    [ ! -e /etc/rr-diagnostics/.v3-cloud-next ] && [ ! -L /etc/rr-diagnostics/.v3-cloud-next ] || return 1
    cloud=/etc/rr-diagnostics/v3-cloud-enabled
    [ ! -L "$cloud" ] && [ -f "$cloud" ] || return 1
    [ "$(stat -c '%u:%g:%a:%h:%s' "$cloud" 2>/dev/null)" = "0:$group:640:1:2" ] || return 1
    [ "$(cat "$cloud" 2>/dev/null)" = 1 ] || return 1
}

# Separate owner opt-in for fixed router-origin DNS/HTTPS, not for cloud delivery.
rr_active_probe_enabled() {
    rr_cache_enabled || return 1
    [ ! -e /etc/rr-diagnostics/.v3-active-probe-next ] && [ ! -L /etc/rr-diagnostics/.v3-active-probe-next ] || return 1
    active_marker=/etc/rr-diagnostics/v3-active-probe-enabled
    [ ! -L "$active_marker" ] && [ -f "$active_marker" ] || return 1
    [ "$(stat -c '%u:%g:%a:%h:%s' "$active_marker" 2>/dev/null)" = "0:$group:640:1:2" ] || return 1
    [ "$(cat "$active_marker" 2>/dev/null)" = 1 ] || return 1
}
