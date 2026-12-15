#!/bin/sh
# Sourced only. Fixed local policy, no writes. A missing/invalid marker fails closed.
# f_type, not the name of the directory. Reject swap to storage; only
# verified kernel zram without a backing device is accepted.
rr_tmpfs() {
    [ ! -L "$1" ] && [ -d "$1" ] &&
      [ "$(stat -f -c '%t' "$1" 2>/dev/null)" = 1021994 ]
}
# Only canonical unsigned decimal values. Callers bound arithmetic operands.
rr_swap_uint() {
    case "$1" in ''|*[!0-9]*|0[0-9]*) return 1;; esac
    [ "${#1}" -le 20 ]
}

rr_zram_read() {
    [ ! -L "$1" ] && [ -f "$1" ] && [ -r "$1" ] || return 1
    IFS= read -r rr_value < "$1" || return 1
}

rr_zram_stats() (
    set -f
    rr_zram_read "$1" || exit 1
    rr_columns=$2
    set -- $rr_value
    [ "$#" -eq "$rr_columns" ] || exit 1
    for rr_value do rr_swap_uint "$rr_value" || exit 1; done
)

rr_zram_ready() (
    set -f
    rr_node=$1 rr_size=$2
    rr_index=${rr_node#/dev/zram}
    rr_swap_uint "$rr_index" && [ "${#rr_index}" -le 7 ] || exit 1
    rr_disk="/sys/devices/virtual/block/zram$rr_index"
    # Check the kernel filesystem and device identity; a zram-like name is not
    # evidence. Match the block node's rdev, the virtual disk and both aliases.
    [ ! -L /sys ] && [ ! -L "$rr_disk" ] && [ -d "$rr_disk" ] &&
      [ -r "$rr_disk" ] && [ -x "$rr_disk" ] &&
      [ "$(stat -f -c '%t' /sys 2>/dev/null)" = 62656572 ] &&
      [ "$(stat -f -c '%t' "$rr_disk" 2>/dev/null)" = 62656572 ] || exit 1
    [ ! -L "$rr_node" ] && [ -b "$rr_node" ] || exit 1
    rr_zram_read "$rr_disk/dev" || exit 1
    rr_major=${rr_value%:*}
    rr_swap_uint "$rr_major" && [ "${#rr_major}" -le 4 ] &&
      [ "$rr_major" -gt 0 ] && [ "$rr_major" -le 4095 ] &&
      [ "$rr_index" -le 1048575 ] &&
      [ "$rr_value" = "$rr_major:$rr_index" ] || exit 1
    [ "$(stat -c '%t:%T' "$rr_node" 2>/dev/null)" = "$(printf '%x:%x' "$rr_major" "$rr_index")" ] || exit 1
    rr_inode=$(stat -L -c '%d:%i' "$rr_disk" 2>/dev/null) || exit 1
    for rr_link in "/sys/block/zram$rr_index" "/sys/dev/block/$rr_major:$rr_index"; do
        [ -L "$rr_link" ] &&
          [ "$(stat -L -c '%d:%i' "$rr_link" 2>/dev/null)" = "$rr_inode" ] || exit 1
    done

    rr_zram_read "$rr_disk/initstate" && [ "$rr_value" = 1 ] || exit 1
    rr_zram_read "$rr_disk/disksize" && rr_swap_uint "$rr_value" &&
      [ "${#rr_value}" -le 15 ] && [ "$((rr_value % 1024))" -eq 0 ] &&
      [ "$rr_size" -lt "$((rr_value / 1024))" ] || exit 1
    rr_zram_stats "$rr_disk/mm_stat" 9 && rr_zram_stats "$rr_disk/io_stat" 4 || exit 1
    rr_zram_read "$rr_disk/comp_algorithm" || exit 1
    rr_active=0
    for rr_compressor in $rr_value; do
        case "$rr_compressor" in
            '['*']') rr_compressor=${rr_compressor#\[}; rr_compressor=${rr_compressor%\]}; rr_active=$((rr_active + 1));;
        esac
        case "$rr_compressor" in ''|*[!a-zA-Z0-9_-]*) exit 1;; esac
    done
    [ "$rr_active" -eq 1 ] || exit 1

    # In Linux 6.6 and 6.12 all five files are compiled as one feature.
    # Require successful directory enumeration before interpreting absence.
    rr_entries=$(ls -A "$rr_disk") || exit 1
    rr_wb=0
    for rr_attr in backing_dev writeback writeback_limit writeback_limit_enable bd_stat; do
        rr_seen=0
        for rr_entry in $rr_entries; do
            [ "$rr_entry" != "$rr_attr" ] || rr_seen=1
        done
        rr_path="$rr_disk/$rr_attr"
        [ ! -L "$rr_path" ] || exit 1
        if [ "$rr_seen" -eq 1 ]; then
            [ -f "$rr_path" ] || exit 1
            rr_wb=$((rr_wb + 1))
        else
            [ ! -e "$rr_path" ] || exit 1
        fi
    done
    case "$rr_wb" in
        0) exit 0;;
        5) ;;
        *) exit 1;;
    esac
    # writeback is a write-only trigger: check existence, never open it.
    rr_zram_read "$rr_disk/backing_dev" && [ "$rr_value" = none ] || exit 1
    rr_zram_read "$rr_disk/writeback_limit" && rr_swap_uint "$rr_value" || exit 1
    rr_zram_read "$rr_disk/writeback_limit_enable" || exit 1
    case "$rr_value" in 0|1) ;; *) exit 1;; esac
    rr_zram_read "$rr_disk/bd_stat" || exit 1
    set -- $rr_value
    [ "$#" -eq 3 ] && [ "$1:$2:$3" = 0:0:0 ] || exit 1
    rr_zram_read "$rr_disk/backing_dev" && [ "$rr_value" = none ]
)

rr_swap_ready() (
    [ "$(stat -f -c '%t' /proc/swaps 2>/dev/null)" = 9fa0 ] || exit 1
    rr_rows=$(cat /proc/swaps) || exit 1
    rr_seen=' '
    printf '%s\n' "$rr_rows" | {
        read -r rr_name rr_type rr_size rr_used rr_prio rr_extra || exit 1
        [ "$rr_name:$rr_type:$rr_size:$rr_used:$rr_prio:$rr_extra" = 'Filename:Type:Size:Used:Priority:' ] || exit 1
        while read -r rr_name rr_type rr_size rr_used rr_prio rr_extra; do
            case "$rr_name" in /dev/zram[0-9]*) ;; *) exit 1;; esac
            [ "$rr_type" = partition ] && [ -z "$rr_extra" ] || exit 1
            rr_swap_uint "$rr_size" && rr_swap_uint "$rr_used" &&
              [ "${#rr_size}" -le 12 ] && [ "${#rr_used}" -le 12 ] &&
              [ "$rr_size" -gt 0 ] && [ "$rr_used" -le "$rr_size" ] || exit 1
            rr_swap_uint "${rr_prio#-}" && [ "${#rr_prio}" -le 11 ] || exit 1
            case "$rr_seen" in *" $rr_name "*) exit 1;; esac
            rr_zram_ready "$rr_name" "$rr_size" || exit 1
            rr_seen="$rr_seen$rr_name "
        done
    }
)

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
    rr_swap_ready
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
