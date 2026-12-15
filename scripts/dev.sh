#!/usr/bin/env bash
# Runs the studio with hot reload: the UI at http://localhost:5174, the API and the worker in Docker.
# Uses the real studio data. Ctrl+C goes back to the normal studio on http://localhost:8765.
set -euo pipefail
cd "$(dirname "$0")/.."
dev=(docker compose -f compose.yaml -f compose.dev.yaml)

back_to_normal() {
  trap - EXIT INT TERM
  kill "${watch:-}" 2>/dev/null || true
  echo "Restarting the normal studio with your latest code..."
  docker compose up -d --build
}

[ -d frontend/node_modules ] || npm --prefix frontend ci
"${dev[@]}" up -d --build
trap back_to_normal EXIT
trap 'exit 130' INT TERM
"${dev[@]}" watch --no-up &
watch=$!
echo "Open http://localhost:5174"
npm --prefix frontend run dev
