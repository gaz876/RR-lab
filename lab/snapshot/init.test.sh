#!/bin/sh
# Offline service contract: temporary paths, synthetic identity, mocked procd.
set -eu
cd "$(dirname "$0")/../.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
mkdir "$tmp/conf" "$tmp/scripts"
chmod 750 "$tmp/conf"
sed -e "s@/etc/rr-diagnostics@$tmp/conf@g" \
    -e "s@/usr/libexec/rr-diagnostics-v2/lab/snapshot@$tmp/scripts@g" \
    -e "s@/etc/passwd@$tmp/passwd@g" \
    -e "s@/etc/group@$tmp/group@g" \
    -e "s@command -v ucode@command -v sh@g" \
    lab/snapshot/rr-diagnostics-v2.init > "$tmp/init"
. "$tmp/init"
[ "$USE_PROCD:$START:$STOP" = 1:95:10 ]
# Use real mode checks, synthetic UID/GID (no account creation or root required).
fake_uid=0
fake_gid=1234
primary_gid=1234
stat() {
    [ "$1" = -c ] && [ "$2" = '%u:%g:%a' ] || return 1
    mode="$(command stat -c '%a' "$3")" || return 1
    printf '%s:%s:%s\n' "$fake_uid" "$fake_gid" "$mode"
}
id() {
    [ "$*" = '-g rrdiag' ] || return 1
    printf '%s\n' "$primary_gid"
}
procd_open_instance() { printf 'open\n' >> "$tmp/calls"; }
procd_set_param() { printf 'param %s\n' "$*" >> "$tmp/calls"; }
procd_close_instance() { printf 'close\n' >> "$tmp/calls"; }
cases=0
reject() {
    : > "$tmp/calls"
    if start_service; then
        printf 'Unexpected acceptance: %s\n' "$1" >&2
        exit 1
    fi
    [ ! -s "$tmp/calls" ]
    cases=$((cases + 1))
}
: > "$tmp/calls"
start_service
[ ! -s "$tmp/calls" ]
cases=$((cases + 1))
touch "$tmp/conf/v2-enabled"
chmod 640 "$tmp/conf/v2-enabled"
touch "$tmp/conf/enabled"
reject simultaneous-v1
rm "$tmp/conf/enabled"
reject missing-loop
touch "$tmp/scripts/loop.sh"
printf 'rrdiag:x:0:1234::/:/bin/false\n' > "$tmp/passwd"
reject root-account
printf 'rrdiag:x:1234:1234::/:/bin/false\n' > "$tmp/passwd"
printf 'rrdiag:x:0:\n' > "$tmp/group"
reject root-group
printf 'rrdiag:x:1234:\n' > "$tmp/group"
primary_gid=1235
reject mismatched-group
primary_gid=1234
chmod 777 "$tmp/conf"
reject unsafe-directory-mode
chmod 750 "$tmp/conf"
fake_uid=1234
reject non-root-directory-owner
fake_uid=0
fake_gid=1235
reject wrong-directory-group
fake_gid=1234
reject absent-endpoint
touch "$tmp/conf/v2-endpoint"
chmod 640 "$tmp/conf/v2-endpoint"
reject absent-token
touch "$tmp/conf/v2-token"
chmod 600 "$tmp/conf/v2-token"
reject wrong-token-mode
chmod 640 "$tmp/conf/v2-token"
mv "$tmp/conf/v2-token" "$tmp/token"
ln -s "$tmp/token" "$tmp/conf/v2-token"
reject symlink-token
rm "$tmp/conf/v2-token"
mv "$tmp/token" "$tmp/conf/v2-token"
mv "$tmp/conf/v2-endpoint" "$tmp/endpoint"
ln -s "$tmp/endpoint" "$tmp/conf/v2-endpoint"
reject symlink-endpoint
rm "$tmp/conf/v2-endpoint"
mv "$tmp/endpoint" "$tmp/conf/v2-endpoint"
mv "$tmp/conf" "$tmp/real-conf"
ln -s "$tmp/real-conf" "$tmp/conf"
reject symlink-directory
rm "$tmp/conf"
mv "$tmp/real-conf" "$tmp/conf"
: > "$tmp/calls"
start_service
cat > "$tmp/expected" <<EOF
open
param command /bin/sh $tmp/scripts/loop.sh
param user rrdiag
param group rrdiag
param term_timeout 65
param limits core=0 0 nofile=64 64
param respawn 3600 30 3
close
EOF
cmp "$tmp/expected" "$tmp/calls"
cases=$((cases + 1))
printf '%s offline init contract cases passed (mocked procd)\n' "$cases"
