# Offcam Studio

**A single-owner studio that writes, renders and publishes faceless videos to YouTube, Facebook and TikTok.** FastAPI + SQLite + FFmpeg worker, React + TypeScript UI, Docker Compose on the owner's PC. One password, no user accounts.

- @.claude/conventions/workflow.md
- @.claude/conventions/code-style.md
- @.claude/conventions/testing.md

## Where things are
- `backend/app/modules/<module>/` and `frontend/src/features/<feature>/`: vertical slices. Each side has its own `CLAUDE.md`, loaded only when working there. Reference: `videos` on both sides.
- `backend/app/worker.py`: the job loops. `docs/modules/README.md`: what each module is for (read only the one you need).
- Root `index.html`: TikTok domain verification served by GitHub Pages. Never change or delete it.

## Rules that protect the channel
- **Never post twice.** An upload that may have gone live is `unverified` and is retried only after the owner confirms.
- **Never lose a video.** Files are deleted only when every target is live.
- **Never hide that content is AI-made.** Every upload sends the platform's AI flag. No metadata faking, no detection evasion.
- **Claude runs on the owner's subscription** through `claude -p`, for the owner only. Never add user accounts, and never pass `ANTHROPIC_API_KEY` to it.
- The owner's keys live only in `.env` (`connections/keys.py`); tokens issued at sign-in live in the vault (`connections/vault.py`). Never log, return or commit them, and never accept a key from the browser.
