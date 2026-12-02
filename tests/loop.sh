#!/bin/sh
# Offline lifecycle tests: mock only local inputs, no network or device changes.
set -eu
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
mkdir "$tmp/bin"
export RR_FIXTURE="$tmp"
export PATH="$tmp/bin:$PATH"
sed "s@/etc/rr-diagnostics/@$tmp/@g; s@/usr/libexec/rr-diagnostics/@$tmp/@g" src/loop.sh > "$tmp/loop.sh"
cp src/delay.sh "$tmp/delay.sh"
cat > "$tmp/send.sh" <<'EOF'
#!/bin/sh
set -eu
printf 'send\n' >> "$RR_FIXTURE/calls"
n="$(wc -l < "$RR_FIXTURE/calls")"
case "$(cat "$RR_FIXTURE/mode")" in
  disable) rm "$RR_FIXTURE/enabled"; exit 0;;
  recover)
    case "$n" in
      1|2) exit 4;;
      3) exit 0;;
      *) rm "$RR_FIXTURE/enabled"; exit 0;;
    esac;;
esac
exit 2
EOF
cat > "$tmp/bin/sleep" <<'EOF'
#!/bin/sh
printf '%s\n' "$1" >> "$RR_FIXTURE/delays"
EOF
chmod +x "$tmp/bin/sleep"
sh "$tmp/loop.sh"
[ ! -e "$tmp/calls" ]
printf '%s\n' disable > "$tmp/mode"
touch "$tmp/enabled"
sh "$tmp/loop.sh"
[ "$(wc -l < "$tmp/calls")" -eq 1 ]
[ ! -e "$tmp/delays" ]
rm "$tmp/calls"
printf '%s\n' recover > "$tmp/mode"
touch "$tmp/enabled"
sh "$tmp/loop.sh"
[ "$(wc -l < "$tmp/calls")" -eq 4 ]
[ "$(cat "$tmp/delays")" = "$(printf '120\n240\n60\n')" ]
[ ! -e "$tmp/enabled" ]
printf '%s\n' '3 offline loop lifecycle cases passed'
