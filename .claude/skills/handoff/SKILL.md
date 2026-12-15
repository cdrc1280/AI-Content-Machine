---
name: handoff
description: Write a short session handoff to .claude/HANDOFF.md so the next session resumes without exploring again. Use at the end of a session, before /clear or /compact, when switching tasks, or on "handoff" / "wrap up".
---

# handoff

1. If `python3 .claude/hooks/docs_sync.py list` prints anything, run `sync-docs` first.
2. Read the current `.claude/HANDOFF.md`, `git status --short`, `git log --oneline -n 5`. Keep items that are still open.
3. Overwrite `.claude/HANDOFF.md`: at most 40 lines, facts only, `file:line` instead of code, nothing `CLAUDE.md` or `docs/` already says.

```markdown
# Handoff: <YYYY-MM-DD> · branch <name>
## Goal
## Done
- <change> → `path:line` (committed <hash> | uncommitted)
## In progress
## Next
1. <the very next action>
## Decisions and traps
## Verify with
```
