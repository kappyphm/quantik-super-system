#!/usr/bin/env bash
# Runs infra/backup-databases.sh against a fake docker command. Usage: infra/tests/backup-databases.test.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/bin" "$WORK/app/infra"
echo data > "$WORK/app/file.txt"
cat > "$WORK/bin/docker" <<'FAKE'
#!/usr/bin/env bash
args="$*"
cat > /dev/null # a command that reads stdin must not eat the script
case "$args" in
  *" ps -aq "*)
    [ "$CASE" = docker-down ] && exit 1
    [ "$CASE" = first-install ] || echo abc ;;
  *"psql"*)
    n=$(cat "$WORK/polls" 2>/dev/null || echo 0); echo $((n + 1)) > "$WORK/polls"
    case "$CASE" in
      scan-stuck) echo 1 ;;
      scan-ends) [ "$n" -ge 2 ] && echo 0 || echo 1 ;;
      psql-down) echo "connection refused" >&2; exit 2 ;;
      *) echo 0 ;;
    esac ;;
  *"pg_dump"*)
    if [ "$CASE" = dump-fails ] && [[ "$args" == *" analysis" ]]; then exit 1; fi
    echo "-- data"
    if [ "$CASE" = dump-cut ] && [[ "$args" == *" screening" ]]; then exit 0; fi
    [ "$CASE" = dump-empty ] || printf -- '--\n-- PostgreSQL database dump complete\n--\n' ;;
esac
FAKE
chmod +x "$WORK/bin/docker"
failed=0
check() { # case expected-exit [weekday hour minute]
  rm -f "$WORK/polls"
  FAKE_NOW="${3:-3 20 00}" CASE="$1" WORK="$WORK" PATH="$WORK/bin:$PATH" APP_DIR="$WORK/app" SCAN_WAIT_SECONDS=3 SCAN_POLL_SECONDS=1 \
    bash -s -- "$1" < "$ROOT/infra/backup-databases.sh" > "$WORK/log" 2>&1
  code=$?
  if { [ "$2" = 0 ] && [ "$code" = 0 ]; } || { [ "$2" != 0 ] && [ "$code" != 0 ]; }; then echo "ok   $1"; else echo "FAIL $1 (exit $code)"; cat "$WORK/log"; failed=1; fi
}
check normal 0
check first-install 0
check before-am 1 "3 11 20"
check just-after-pm 1 "5 15 02"
check well-before-am 0 "3 11 14"
check after-am 0 "3 11 33"
check saturday 0 "6 11 20"
check eight-oclock 0 "1 08 09"
check scan-ends 0
check scan-stuck 1
check psql-down 1
check docker-down 1
check dump-fails 1
check dump-cut 1
check dump-empty 1
[ -s "$WORK/app/backups/normal/identity.sql" ] && [ -s "$WORK/app/backups/normal/source.tgz" ] && echo "ok   files written" || { echo "FAIL files"; failed=1; }
exit "$failed"
