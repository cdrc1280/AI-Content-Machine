#!/usr/bin/env bash
# Read-only: what a commit would cover.
echo "== pending docs"; python3 .claude/hooks/docs_sync.py list
echo "== branch"; git branch --show-current
echo "== status"; git status --short -uall
echo "== diff"; git diff HEAD --stat | tail -n 40
