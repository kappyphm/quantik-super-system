#!/usr/bin/env bash
# Runs on the VPS before every deploy: source archive plus a dump of each database.
# Any failure stops the deploy, because the new version must never start without a way back.
# Usage: infra/backup-databases.sh <timestamp>
# Env: APP_DIR (default /opt/quantik-super), SCAN_WAIT_SECONDS (default 3600), SCAN_POLL_SECONDS (default 30)
set -euo pipefail
TS="${1:?timestamp required}"
cd "${APP_DIR:-/opt/quantik-super}"
OUT="backups/$TS"
# This script is itself read from stdin over ssh, so no command may consume it.
compose() { docker compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml --env-file infra/.env "$@" </dev/null; }

umask 077
mkdir -p "$OUT"
# tar exits 1 when a file changes while it is read; the archive is still usable then.
tar --exclude=infra/.env --exclude=infra/secrets --exclude=backups --exclude=.git -czf "$OUT/source.tgz" . || [ $? -eq 1 ]
tar -tzf "$OUT/source.tgz" >/dev/null

# Assigned first: a failing docker command must stop here, not look like an empty list.
containers="$(compose ps -aq identity-db screening-db analysis-db)"
if [ -z "$containers" ]; then
  echo "no database containers yet: first install, nothing to dump"
  exit 0
fi

# Restarting screening during a run loses that session's board, and there is no catch-up run.
running() {
  compose exec -T screening-db psql -U postgres -d screening -tAc \
    "select count(*) from screening_runs where status = 'RUNNING' and created_at > now() - interval '2 hours'"
}
# Building the new version takes minutes, so a deploy also waits out a session about to start
# (11:30 and 15:00 on weekdays) and the first minutes after it, when the run is being created.
near_session() {
  local now weekday minutes at
  now="${FAKE_NOW:-$(TZ=Asia/Ho_Chi_Minh date '+%u %H %M')}"
  read -r weekday hour minute <<< "$now"
  [ "$weekday" -le 5 ] || return 1
  minutes=$((10#$hour * 60 + 10#$minute))
  for at in $((11 * 60 + 30)) $((15 * 60)); do
    if [ "$minutes" -ge $((at - 15)) ] && [ "$minutes" -lt $((at + 3)) ]; then return 0; fi
  done
  return 1
}
waited=0
active="$(running)"
while [ "$active" != "0" ] || near_session; do
  if [ "$waited" -ge "${SCAN_WAIT_SECONDS:-3600}" ]; then
    echo "a screening run is in progress or about to start; deploy again when it is done" >&2
    exit 1
  fi
  echo "waiting for the screening session"
  sleep "${SCAN_POLL_SECONDS:-30}"
  waited=$((waited + ${SCAN_POLL_SECONDS:-30}))
  active="$(running)"
done

for db in identity screening analysis; do
  compose exec -T "$db-db" pg_dump -U postgres "$db" > "$OUT/$db.sql"
  # pg_dump writes this line last, so a dump cut short is caught as well as an empty one.
  if ! tail -n 10 "$OUT/$db.sql" | grep -q "PostgreSQL database dump complete"; then
    echo "dump of $db is incomplete" >&2
    exit 1
  fi
done
echo "backup complete: $OUT"
