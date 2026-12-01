#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
git pull origin main
docker compose -f infra/docker-compose.yml --env-file infra/.env up -d --build
