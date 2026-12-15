#!/bin/sh
# Read-only; no raw output, mount sources, paths from config, or logs.
set -efu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C PATH
set +f
for p in /sys/class/mtd/mtd[0-9]* /sys/class/ubi/ubi[0-9]*; do
    [ -d "$p" ] || continue
    b=${p##*/}
    case "$b" in
      mtd*) n=${b#mtd}; fields='size erasesize ecc_strength ecc_step_size corrected_bits ecc_failures bad_blocks bbt_blocks';;
      ubi*) n=${b#ubi}; fields='mtd_num max_ec bad_peb_count reserved_for_bad avail_eraseblocks total_eraseblocks eraseblock_size ro_mode';;
    esac
    case "$n" in ''|*[!0-9]*) continue;; esac
    for f in $fields; do
        value=unknown
        if [ -r "$p/$f" ]; then
            { IFS= read -r value <"$p/$f"; } 2>/dev/null || value=unknown
        fi
        case "$value" in ''|*[!0-9]*) value=unknown;; esac
        [ "${#value}" -le 20 ] || value=unknown
        printf '%s.%s=%s\n' "$b" "$f" "$value"
    done
done
awk '$5=="/"||$5=="/overlay"||$5=="/tmp" {
 for(i=7;i<NF;i++)if($i=="-"){
   if($(i+1)~/^(overlay|tmpfs|ubifs|squashfs)$/)print $5, $(i+1);else print $5,"other";
   break
 }
}' /proc/self/mountinfo
