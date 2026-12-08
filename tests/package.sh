#!/bin/sh
# Exercise the exact package install recipe against an isolated staging root.
set -eu
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
mkdir -p "$tmp/include" "$tmp/root"
cat > "$tmp/rules.mk" <<'EOF'
INSTALL_DIR:=install -d -m0755
INSTALL_BIN:=install -m0755
INSTALL_DATA:=install -m0644
EOF
cat > "$tmp/include/package.mk" <<'EOF'
define BuildPackage
.PHONY: stage
stage:
	$(call Package/$(1)/install,$(DESTDIR))
endef
EOF
make -s -f packaging/Makefile TOPDIR="$tmp" INCLUDE_DIR="$tmp/include" DESTDIR="$tmp/root" stage
for name in sample send loop inventory; do
    target="$tmp/root/usr/libexec/rr-diagnostics/$name.sh"
    [ "$(stat -c '%a' "$target")" = 755 ]
    cmp "src/$name.sh" "$target"
done
for name in delay; do
    target="$tmp/root/usr/libexec/rr-diagnostics/$name.sh"
    [ "$(stat -c '%a' "$target")" = 644 ]
    cmp "src/$name.sh" "$target"
done
target="$tmp/root/usr/share/rr-diagnostics/rr-diagnostics.init"
[ "$(stat -c '%a' "$target")" = 644 ]
cmp openwrt/rr-diagnostics.init "$target"
[ "$(find "$tmp/root" -type f | wc -l)" -eq 6 ]
[ ! -e "$tmp/root/etc" ]
[ -z "$(find "$tmp/root" -type l -print)" ]
printf '%s\n' 'Package staging: 6 expected files, modes verified, no credentials or automatic startup'
