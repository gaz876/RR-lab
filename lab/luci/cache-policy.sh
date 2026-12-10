#!/bin/sh
# Sourced only. Fixed local policy, no writes. A missing/invalid marker fails closed.
rr_cache_enabled() {
    [ ! -L /etc/rr-diagnostics ] && [ -d /etc/rr-diagnostics ] || return 1
    [ "$(stat -c '%u:%a' /etc/rr-diagnostics 2>/dev/null)" = "0:750" ] || return 1
    # Never run the v3 lifecycle alongside a configured v1/v2 sender.
    for old in /etc/rr-diagnostics/enabled /etc/rr-diagnostics/v2-enabled; do
        [ ! -e "$old" ] && [ ! -L "$old" ] || return 1
    done
    marker=/etc/rr-diagnostics/v3-enabled
    [ ! -L "$marker" ] && [ -f "$marker" ] || return 1
    [ "$(stat -c '%u:%a:%h:%s' "$marker" 2>/dev/null)" = "0:640:1:2" ] || return 1
    [ "$(cat "$marker" 2>/dev/null)" = 1 ] || return 1
}
