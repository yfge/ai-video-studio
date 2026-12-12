#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname "$0")" && pwd)
cd "$SCRIPT_DIR"

if [ ! -f .env ]; then
  echo "[dev_in_docker] Missing .env; run ./init_env.sh dev and set required keys." >&2
  exit 1
fi

compose_files=(-f docker-compose.dev.yml)
if [[ -n "${CODEX_HOST_AUTH_PATH:-}" ]] || grep -Eq '^CODEX_HOST_AUTH_PATH=[^[:space:]#]+' .env; then
  compose_files+=(-f docker-compose.codex.yml)
fi

echo "[dev_in_docker] Building dev images..."
docker compose "${compose_files[@]}" build

echo "[dev_in_docker] Starting stack (Ctrl+C to stop)..."
docker compose "${compose_files[@]}" up
