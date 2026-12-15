# Workflow

## Steps
1. **Clarify** only what is not obvious: business rules, conflicts, anything that posts or deletes. When a tool or library must be chosen, ask and put the best option first with a one-line reason. State other defaults as assumptions.
2. **Plan** work of more than one phase in `docs/handoffs/NNN-<feature>.md` from `TEMPLATE.md`. Smaller work needs no file.
3. **Build** code and tests together, the smallest change that meets the goal. Then `scripts/check.sh` once.
4. **High risk** (uploads, scheduling, deletion, auth, secrets): one `reviewer` pass on the diff.
5. **Report**, then stop. The owner commits; `git-commit` writes the message. Never stage, commit, reset or push unless asked.

## Output
- Lead with the result. Then what changed (one line per file or group), how to test, and open risks. Skip any part that is empty.
- Plain short sentences. No preamble, no recap of the request, no options that were not chosen.
- Don't print whole files or diffs. Point to `path:line`.
- If something is untested or failed, say so first.

## Tokens
- Start: read `.claude/HANDOFF.md` if present. Switching task or ending: run `handoff`, then suggest `/clear`.
- Find code: `grep` first for a name or message, then read only the needed lines. For "what depends on X" across modules: `graphify explain "<symbol>"` or `graphify path "<a>" "<b>"`. Never open `graph.json`.
- Don't read lock files, `schema.d.ts`, `styles.json`, build output or a file you just edited.
- Keep command output short: `-q`, `| tail -n 20`. Full logs stay in the files `check.sh` names.
- Don't rerun a green check. Make independent tool calls together.

## Agents
Only for an independent view or a large separate job: each one starts cold and costs more than doing it here. Pass the model: `Explore` haiku, `tester` and `docs` sonnet, `reviewer` sonnet, or opus for uploads, scheduling and auth. Give exact files and scope; replies are 5 lines or fewer.
