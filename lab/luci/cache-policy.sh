#!/bin/sh
# Sourced only. Fixed local policy, no writes. A missing/invalid marker fails closed.
rr_cache_enabled() {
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
