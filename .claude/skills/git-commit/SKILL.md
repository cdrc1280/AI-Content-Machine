---
name: git-commit
description: Write one Conventional Commit message for the current changes plus the exact git commands for the owner to run. Use on "commit", "commit message" or /git-commit. Never stages, commits or pushes.
---

# git-commit (message only)

1. `bash .claude/skills/git-commit/inspect.sh`. If it lists pending docs, run `sync-docs` first.
2. `git diff -- <file>` only where the name does not explain the change.
3. Never include `.env`, `data/`, `.claude/settings.local.json`, or lock files that changed by accident. Warn instead.
4. Subject: `type(scope): summary`, imperative, lowercase, no period, at most 72 characters. Types: `feat fix refactor test chore docs style perf`. Scope: the main module.
5. More than one change: add 1-8 `- ` bullets, one per change, no file paths. Mention migrations.
6. Output `git add <explicit paths>` (never `-A` or `.`), then `git commit -F - <<'MSG' ... MSG`, and say nothing was staged or committed.
