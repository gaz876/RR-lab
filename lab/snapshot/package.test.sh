#!/bin/sh
# Stage the actual recipe without installation or any network request.
set -eu
cd "$(dirname "$0")/../.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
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
make -s -f lab/snapshot/package/Makefile TOPDIR="$tmp" INCLUDE_DIR="$tmp/include" DESTDIR="$tmp/root" stage
base="$tmp/root/usr/libexec/rr-diagnostics-v2"
for path in src/sample.sh src/inventory.sh lab/services/collect.sh lab/snapshot/collect.sh lab/snapshot/send.sh; do
    test "$(stat -c '%a' "$base/$path")" = 755
    cmp "$path" "$base/$path"
    sh -n "$base/$path"
done
for path in lab/services/status.uc lab/snapshot/encode.uc; do
    test "$(stat -c '%a' "$base/$path")" = 644
    cmp "$path" "$base/$path"
done
test "$(find "$tmp/root" -type f | wc -l)" -eq 7
test ! -e "$tmp/root/etc"
test ! -e "$tmp/root/usr/libexec/rr-diagnostics"
test -z "$(find "$tmp/root" -type l -print)"
printf '%s\n' 'V2 package staging: 7 files, separate paths, no credentials or startup'
