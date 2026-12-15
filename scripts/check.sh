#!/usr/bin/env bash
# One check run per change. Checks only the side that changed; --all checks both.
# Usage, from the repo root: scripts/check.sh [--all] [pytest args]
set -u
cd "$(dirname "$0")/.." || exit 1
LOGS="${TMPDIR:-/tmp}/acm-check-$(id -u)"
mkdir -p "$LOGS"
FAILED=0

run() { # name, folder, command...
    local name=$1 dir=$2; shift 2
    if (cd "$dir" && "$@") >"$LOGS/$name.log" 2>&1; then
        echo "PASS  $name"
    else
        FAILED=1
        echo "FAIL  $name  (log: $LOGS/$name.log)"
        tail -n 25 "$LOGS/$name.log" | sed 's/^/      /'
    fi
}

ALL=0; [ "${1:-}" = "--all" ] && { ALL=1; shift; }
CHANGED="$({ git diff --name-only HEAD; git ls-files -o --exclude-standard; } | sort -u)"
touched() { [ $ALL = 1 ] || grep -q "^$1/" <<<"$CHANGED"; }

if touched backend || [ $# -gt 0 ]; then
    run format backend uv run ruff format --check .
    run ruff backend uv run ruff check .
    run mypy backend uv run mypy app
    run tests backend uv run pytest -q "$@"
    tail -n 1 "$LOGS/tests.log"
fi
if touched frontend; then
    run types frontend npm run -s types
    run lint frontend npm run -s lint
fi
[ $FAILED = 0 ] && echo "RESULT: all green" || echo "RESULT: failures above"
exit $FAILED
