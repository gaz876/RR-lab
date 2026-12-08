#!/bin/sh
# Offline lifecycle tests: mock only local inputs, no network or device changes.
set -eu
cd "$(dirname "$0")/../.."
tmp="$(mktemp -d)"
loop_pid=''
real_sleep="$(command -v sleep)"
export RR_REAL_SLEEP="$real_sleep"
cleanup() {
    if [ -n "$loop_pid" ]; then
        kill -TERM "$loop_pid" 2>/dev/null || :
        wait "$loop_pid" 2>/dev/null || :
    fi
    rm -rf "$tmp"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
mkdir "$tmp/bin"
export RR_FIXTURE="$tmp"
export PATH="$tmp/bin:$PATH"
sed "s@/etc/rr-diagnostics/@$tmp/@g; s@/usr/libexec/rr-diagnostics-v2/lab/snapshot/@$tmp/@g; s@PATH=/usr/sbin:/usr/bin:/sbin:/bin@PATH=$tmp/bin:/usr/sbin:/usr/bin:/sbin:/bin@g" lab/snapshot/loop.sh > "$tmp/loop.sh"
cp lab/snapshot/delay.sh "$tmp/delay.sh"
cat > "$tmp/send.sh" <<'EOF'
#!/bin/sh
set -eu
printf 'send\n' >> "$RR_FIXTURE/calls"
n="$(wc -l < "$RR_FIXTURE/calls")"
case "$(cat "$RR_FIXTURE/mode")" in
  disable) rm "$RR_FIXTURE/v2-enabled"; exit 0;;
  hold) exit 0;;
  in-flight)
    touch "$RR_FIXTURE/sending"
    "$RR_REAL_SLEEP" 2
    touch "$RR_FIXTURE/send-complete"
    exit 0;;
  prolonged)
    case "$n" in
      1|2|3|4|5|6) exit 4;;
      7) exit 0;;
      *) rm "$RR_FIXTURE/v2-enabled"; exit 0;;
    esac;;
  auth)
    case "$n" in
      1) exit 5;;
      2) exit 0;;
      *) rm "$RR_FIXTURE/v2-enabled"; exit 0;;
    esac;;
  recover)
    case "$n" in
      1|2) exit 4;;
      3) exit 0;;
      *) rm "$RR_FIXTURE/v2-enabled"; exit 0;;
    esac;;
esac
exit 2
EOF
cat > "$tmp/bin/sleep" <<'EOF'
#!/bin/sh
printf '%s\n' "$1" >> "$RR_FIXTURE/delays"
if [ "$(cat "$RR_FIXTURE/mode")" = hold ]; then
    printf '%s\n' "$$" > "$RR_FIXTURE/sleeper"
    exec "$RR_REAL_SLEEP" 60
fi
EOF
chmod +x "$tmp/bin/sleep"
sh "$tmp/loop.sh"
[ ! -e "$tmp/calls" ]
touch "$tmp/v2-enabled" "$tmp/enabled"
sh "$tmp/loop.sh"
[ ! -e "$tmp/calls" ]
rm "$tmp/enabled" "$tmp/v2-enabled"
printf '%s\n' disable > "$tmp/mode"
touch "$tmp/v2-enabled"
sh "$tmp/loop.sh"
[ "$(wc -l < "$tmp/calls")" -eq 1 ]
[ ! -e "$tmp/delays" ]
rm "$tmp/calls"
printf '%s\n' recover > "$tmp/mode"
touch "$tmp/v2-enabled"
sh "$tmp/loop.sh"
[ "$(wc -l < "$tmp/calls")" -eq 4 ]
[ "$(cat "$tmp/delays")" = "$(printf '120\n240\n60\n')" ]
[ ! -e "$tmp/v2-enabled" ]
rm "$tmp/calls" "$tmp/delays"
printf '%s\n' prolonged > "$tmp/mode"
touch "$tmp/v2-enabled"
sh "$tmp/loop.sh"
[ "$(wc -l < "$tmp/calls")" -eq 8 ]
[ "$(cat "$tmp/delays")" = "$(printf '120\n240\n480\n900\n900\n900\n60\n')" ]
rm "$tmp/calls" "$tmp/delays"
printf '%s\n' auth > "$tmp/mode"
touch "$tmp/v2-enabled"
sh "$tmp/loop.sh"
[ "$(wc -l < "$tmp/calls")" -eq 3 ]
[ "$(cat "$tmp/delays")" = "$(printf '900\n60\n')" ]
rm "$tmp/calls" "$tmp/delays"
# Exercise actual shell signal handling while the child is sleeping.
printf '%s\n' hold > "$tmp/mode"
touch "$tmp/v2-enabled"
sh "$tmp/loop.sh" &
loop_pid=$!
i=0
while [ ! -s "$tmp/sleeper" ] && [ "$i" -lt 50 ]; do
    "$real_sleep" 0.1
    i=$((i + 1))
done
[ -s "$tmp/sleeper" ]
child="$(cat "$tmp/sleeper")"
case "$child" in ''|*[!0-9]*) echo "Invalid child PID" >&2; exit 1;; esac
[ "$child" -gt 1 ]
kill -0 "$child" 2>/dev/null
"$real_sleep" 0.1
kill -TERM "$loop_pid"
i=0
while kill -0 "$loop_pid" 2>/dev/null && [ "$i" -lt 50 ]; do
    "$real_sleep" 0.1
    i=$((i + 1))
done
if kill -0 "$loop_pid" 2>/dev/null; then
    echo "Loop did not stop" >&2; exit 1
fi
wait "$loop_pid"
loop_pid=''
if kill -0 "$child" 2>/dev/null; then
    echo "Sleeping child survived stop" >&2; exit 1
fi
[ "$(wc -l < "$tmp/calls")" -eq 1 ]
[ "$(cat "$tmp/delays")" = 60 ]
# TERM during a bounded synchronous send: no subsequent send or idle wait.
rm "$tmp/calls" "$tmp/delays" "$tmp/sleeper"
printf '%s\n' in-flight > "$tmp/mode"
touch "$tmp/v2-enabled"
sh "$tmp/loop.sh" &
loop_pid=$!
i=0
while [ ! -e "$tmp/sending" ] && [ "$i" -lt 50 ]; do
    "$real_sleep" 0.1
    i=$((i + 1))
done
[ -e "$tmp/sending" ]
[ ! -e "$tmp/send-complete" ]
kill -TERM "$loop_pid"
i=0
while kill -0 "$loop_pid" 2>/dev/null && [ "$i" -lt 60 ]; do
    "$real_sleep" 0.1
    i=$((i + 1))
done
if kill -0 "$loop_pid" 2>/dev/null; then
    echo "Loop did not stop after bounded send" >&2; exit 1
fi
wait "$loop_pid"
loop_pid=''
[ -e "$tmp/send-complete" ]
[ "$(wc -l < "$tmp/calls")" -eq 1 ]
[ ! -e "$tmp/delays" ]
# A new local start must not inherit the previous process's backoff.
rm "$tmp/calls"
printf '%s\n' recover > "$tmp/mode"
touch "$tmp/v2-enabled"
sh "$tmp/loop.sh"
[ "$(cat "$tmp/delays")" = "$(printf '120\n240\n60\n')" ]
[ ! -e "$tmp/v2-enabled" ]
printf '%s\n' '9 offline v2 loop lifecycle cases passed'
