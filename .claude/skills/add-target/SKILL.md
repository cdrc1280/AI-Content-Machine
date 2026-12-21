---
name: add-target
description: Add a new publishing platform or post format (for example Instagram Reels) and keep the enum, dispatcher, vault, API, UI and tests in step. Use only when a task adds or removes a publishing target.
---

# add-target

Read the platform's current official API docs first: upload steps, token lifetime, and its AI-content flag.

1. `publishing/targets.py`: enum case `<platform>` or `<platform>_<format>`; check `is_portrait`.
2. `connections/keys.py`, `compose.yaml` and `.env.example`: the owner's keys. `connections/vault.py`: a `Secret` case for its sign-in token. `publishing/dispatch.py`: `NEEDS` and the `publish` match.
3. `publishing/<platform>.py`: `check()` and `publish(post)`. Use `http.call`, with `commits=True` on the request that makes the post live. Send the AI flag. Put problems after the post is live in `Published.warning`.
4. `connections/router.py`: `Service`, test and connect routes. Then `npm run api` in `frontend/`.
5. UI: `TARGETS` in `features/videos/status.tsx`, a section in `features/connections/connections-page.tsx`.
6. Tests in `tests/test_publishing.py`: the AI flag is sent, and a drop on the final call raises `PublishUncertain`.
7. Update `docs/modules/publishing.md`, then `scripts/check.sh`.
