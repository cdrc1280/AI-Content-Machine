#!/usr/bin/env bash
# PostToolUse: formats the edited Python file and records which module doc may now be wrong.
# Always exits 0. Silent unless the formatter fails.
root="${CLAUDE_PROJECT_DIR:-$(pwd)}"
file="$(python3 -c 'import json,sys
try: print(json.load(sys.stdin).get("tool_input", {}).get("file_path", "") or "")
except Exception: pass' 2>/dev/null)"
[ -f "$file" ] || exit 0

printf '%s\n' "$file" | CLAUDE_PROJECT_DIR="$root" python3 "$root/.claude/hooks/docs_sync.py" paths

ruff="$root/backend/.venv/bin/ruff"
case "$file" in
    "$root/backend/"*.py)
        [ -x "$ruff" ] && cd "$root/backend" && { "$ruff" format -q "$file" 2>&1 | tail -n 10 >&2; } ;;
esac
exit 0
