---
name: sync-docs
description: Update the docs a change made wrong (docs/modules, README, CLAUDE.md files, conventions). Use on /sync-docs; git-commit and handoff run it too.
---

# sync-docs

Use diffs and grep, not whole files. Never edit `docs/handoffs/` or `.claude/HANDOFF.md`.

1. `python3 .claude/hooks/docs_sync.py list`. Nothing printed: stop.
2. Per entry: `git diff HEAD -- <files>` (already committed: `git log -p -2 -- <files>`).
3. Grep README.md, CLAUDE.md, `.claude/`, `docs/modules/` and both area `CLAUDE.md` files for every renamed or removed name, route, setting or command.
4. Fix only what is now wrong or missing, in the doc's own format. `[NEW]`: add `docs/modules/<module>.md` from `_template.md`, a row in `docs/modules/README.md`, and the folder in `DOC_OF` in `docs_sync.py`.
5. `python3 .claude/hooks/docs_sync.py clear`. Reply with one line per doc changed, or "docs already current".
