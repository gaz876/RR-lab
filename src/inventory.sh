#!/bin/sh
# Offline candidate: read-only package metadata; no configuration or network access.
set -eu
[ "$#" -eq 0 ] || exit 2
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH LC_ALL=C
umask 077
manager=unknown
if command -v apk >/dev/null 2>&1; then
    manager=apk
fi
if command -v opkg >/dev/null 2>&1; then
    if [ "$manager" = apk ]; then manager=ambiguous; else manager=opkg; fi
fi
dir="$(mktemp -d /tmp/rr-inventory.XXXXXX)" || exit 1
trap 'rm -rf "$dir"' EXIT
trap 'exit 1' HUP INT TERM
valid=0
# Limit both duration and file size; no partial listing accepted on failure.
case "$manager" in
    apk|opkg)
        if command -v timeout >/dev/null 2>&1 &&
            (ulimit -S -f 256 && case "$manager" in
                apk) timeout -s KILL 5 apk --no-network query --fields name,version --installed '*' ;;
                opkg) timeout -s KILL 5 opkg list-installed ;;
            esac) >"$dir/list" 2>/dev/null &&
            [ "$(wc -c <"$dir/list")" -le 131072 ]; then
            valid=1
        fi
        ;;
esac
[ "$valid" -eq 1 ] || : >"$dir/list"
# Only fixed package names and validated versions are emitted. Malformed listings
# invalidate absence claims, including duplicates and incomplete apk records.
awk -v manager="$manager" -v valid="$valid" '
BEGIN {
    n=split("apk-tools opkg busybox curl procd podkop luci-app-podkop sing-box tailscale dnsmasq dnsmasq-full firewall4 apk-mbedtls zeroblock zapret2 sing-box-rr xray-core tailscale-lite", names, " ")
    for(i=1;i<=n;i++) wanted[names[i]]=1
}
function remember(name, ver) {
    if(name !~ /^[A-Za-z0-9][A-Za-z0-9.+_-]*$/ || length(name)>128 || name in seen || ver=="") { bad=1; return }
    seen[name]=1
    count++
    if(name in wanted) {
        if(length(ver)<=48 && ver ~ /^[0-9][0-9A-Za-z.+~_-]*$/) versions[name]=ver
        else invalid[name]=1
    }
}
{
    if(length($0)>512) { bad=1; next }
    if(manager=="apk") {
        if($0=="") { if(pending!="") bad=1; next }
        if($0 ~ /^Name: /) {
            if(pending!="") bad=1
            pending=substr($0,7)
            if(pending=="") bad=1
        } else if($0 ~ /^Version: / && pending!="") {
            remember(pending,substr($0,10)); pending=""
        } else bad=1
    } else if(manager=="opkg") {
        sep=index($0," - ")
        if(sep<=1) bad=1
        else remember(substr($0,1,sep-1),substr($0,sep+3))
    }
}
END {
    # A successful but empty/incomplete listing cannot establish absence.
    if(pending!="" || count==0 || !("busybox" in seen)) bad=1
    printf "{\"v\":2,\"manager\":\"%s\",\"packages\":{",manager
    for(i=1;i<=n;i++) {
        name=names[i]
        printf "%s\"%s\":",i==1?"":",",name
        if(!valid || bad || name in invalid) printf "{\"state\":\"unknown\"}"
        else if(name in versions && length(versions[name])>18) printf "{\"state\":\"installed\"}"
        else if(name in versions) printf "{\"state\":\"installed\",\"version\":\"%s\"}",versions[name]
        else printf "{\"state\":\"absent\"}"
    }
    print "}}"
}' "$dir/list"
