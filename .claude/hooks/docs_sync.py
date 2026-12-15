#!/usr/bin/env python3
"""Records which docs a code change may have made wrong, for the sync-docs skill.

paths    changed paths on stdin, one per line (format hook, git post-commit and post-merge)
session  SessionStart hook: one line if docs are pending, otherwise nothing
list     pending docs with the files that changed
clear    empty the list after the docs were updated
"""

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
PENDING = ROOT / ".claude" / "state" / "docs-pending"

# Module or feature folder -> the doc in docs/modules/ that covers it.
DOC_OF = {
    "content": "production", "production": "production",
    "publishing": "publishing", "connections": "publishing", "schedule": "publishing",
    "videos": "videos", "studio": "videos",
    "auth": "platform", "settings": "platform", "system": "platform",
    "facts": "production", "agents": "agents", "series": "series", "dashboard": "dashboard",
    "library": "library", "looks": "library", "voices": "library", "licenses": "library",
    "channel": "channel", "costs": "channel", "profile": "profile", "notifications": "profile",
}  # fmt: skip
SETUP = re.compile(r"^(Dockerfile|compose\.yaml|scripts/|\.githooks/|\.env\.example|backend/pyproject\.toml|frontend/package\.json)")


def doc_for(path: str) -> str | None:
    if os.path.isabs(path):
        path = os.path.relpath(path, ROOT)
    module = re.match(r"^(?:backend/app/modules|frontend/src/features)/([^/]+)/", path)
    if module:
        return DOC_OF.get(module[1], f"{module[1]} [NEW: no doc yet]")
    if path.startswith("backend/app/worker.py"):
        return "videos"
    if path.startswith(("backend/app/shared/", "backend/app/main.py")):
        return "platform"
    return "setup (README.md, testing.md)" if SETUP.match(path) else None


def read() -> dict[str, list[str]]:
    pending: dict[str, list[str]] = {}
    if PENDING.exists():
        for line in PENDING.read_text().splitlines():
            doc, _, file = line.partition("\t")
            pending.setdefault(doc, []).append(file)
    return pending


def record(paths: list[str]) -> None:
    known = {(doc, file) for doc, files in read().items() for file in files}
    new = []
    for path in filter(None, (p.strip() for p in paths)):
        doc = doc_for(path)
        item = (doc, os.path.relpath(path, ROOT) if os.path.isabs(path) else path)
        if doc and item not in known:
            known.add(item)
            new.append(f"{item[0]}\t{item[1]}\n")
    if new:
        PENDING.parent.mkdir(parents=True, exist_ok=True)
        with PENDING.open("a") as f:
            f.writelines(new)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "paths":
        record(sys.stdin.read().splitlines())
    elif mode == "list":
        for doc, files in read().items():
            print(f"{doc}: {' '.join(files[:8])}" + (f" (+{len(files) - 8} more)" if len(files) > 8 else ""))
    elif mode == "clear":
        PENDING.unlink(missing_ok=True)
    elif mode == "session" and (pending := read()):
        note = f"Docs pending for: {', '.join(pending)}. Handle them at commit or handoff with sync-docs, not now."
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": note}}))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # a docs helper must never break the session
        print(f"docs_sync: {e}", file=sys.stderr)
