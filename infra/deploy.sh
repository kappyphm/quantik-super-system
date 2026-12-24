#!/usr/bin/env bash
# Deploy quantik-super-system to the VPS.
# Usage:
#   infra/deploy.sh [--dry-run] <git-ref>
# Environment: DEPLOY_HOST (default root@103.90.225.237),
#              DEPLOY_KEY (default ~/workspace/quantik-cd-key on the operator machine),
#              DEPLOY_DIR (default /opt/quantik-super)
# The script never runs against production unless invoked without --dry-run
# by an operator. A failed backup stops the deploy; the previous git ref is
# recorded for rollback. This path does not wait for CI.
set -euo pipefail

DRY_RUN=0
REF=""
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    *) REF="$arg" ;;
  esac
done
if [ -z "$REF" ]; then
  echo "usage: infra/deploy.sh [--dry-run] <git-ref>" >&2
  exit 2
fi
DEPLOY_HOST="${DEPLOY_HOST:-root@103.90.225.237}"
DEPLOY_DIR="${DEPLOY_DIR:-/opt/quantik-super}"
SSH_OPTS=(-o StrictHostKeyChecking=accept-new -o ConnectTimeout=20)
if [ -n "${DEPLOY_KEY:-}" ]; then SSH_OPTS+=(-i "$DEPLOY_KEY"); fi

run() {
  if [ "$DRY_RUN" = "1" ]; then
    printf '[dry-run] %s\n' "$*"
  else
    "$@"
  fi
}

remote() {
  run ssh "${SSH_OPTS[@]}" "$DEPLOY_HOST" "$1"
}

TS="$(date +%Y%m%d-%H%M%S)"
echo "== quantik-super-system deploy =="
echo "host=$DEPLOY_HOST dir=$DEPLOY_DIR ref=$REF dry_run=$DRY_RUN ts=$TS"

remote "mkdir -p $DEPLOY_DIR/backups/$TS $DEPLOY_DIR/releases"
remote "cd $DEPLOY_DIR && git rev-parse HEAD > backups/$TS/previous-ref.txt 2>/dev/null || echo none > backups/$TS/previous-ref.txt"
if [ "$DRY_RUN" = "1" ]; then
  printf '[dry-run] backup-databases.sh %s on %s\n' "$TS" "$DEPLOY_HOST"
else
  ssh "${SSH_OPTS[@]}" "$DEPLOY_HOST" "APP_DIR=$DEPLOY_DIR bash -s -- $TS" < "$(dirname "$0")/backup-databases.sh"
fi
remote "cd $DEPLOY_DIR && git fetch origin && git checkout $REF && git pull --ff-only origin $REF"
remote "cd $DEPLOY_DIR && docker compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml --env-file infra/.env up -d --build"
remote "cd $DEPLOY_DIR && docker compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml --env-file infra/.env restart gateway"
remote "cd $DEPLOY_DIR && for svc in identity screening analysis; do for i in \$(seq 1 20); do curl -fsS http://localhost/api/\$svc/health/ready >/dev/null 2>&1 && break || sleep 5; done; curl -fsS http://localhost/api/\$svc/health/ready; echo; done"
echo "deploy finished ref=$REF"
echo "rollback: ssh $DEPLOY_HOST 'cd $DEPLOY_DIR && git checkout \$(cat backups/$TS/previous-ref.txt) && docker compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml --env-file infra/.env up -d --build'"
