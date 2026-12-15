# Videos: from an idea to a finished post

**Why:** the owner must always know what each video is doing and stay in control of what goes live.
**UI:** Studio, Videos. **Code:** `backend/app/modules/videos` (`production.py` runs the stages), `backend/app/worker.py`, `frontend/src/features/{studio,videos}`.

## Statuses
`queued` → `producing` → (`needs_review`) → `ready` (review) or `scheduled` → `publishing` → `published` | `partial` | `failed`. Also `cancelled`.

`needs_review` stops before rendering: `hold` says why: a claim without a source, an editor who is still not happy, or a used-up budget.

## Rules
- A topic that shares nearly all its words with an earlier video is refused (`content/similarity.Covered`). One that is only close in meaning goes to the Scout to decide, and research refuses one that leaves no new angle.
- The first 5 videos wait for the owner in every mode, until the setting is off (`actions.must_review`).
- A short goes only to vertical targets, a long video only to wide ones (`actions.queue_publications`).
- Work folders are deleted after the days set in Settings; finished files stay (`retention.delete_old_work`).
- A batch holds 1-40 videos. Claude picks the topics, except for a single video with a typed topic (`worker.expand_batch`).
- Review mode never posts by itself (`worker._finish_render`).
- Retry uploads only failed targets. Live targets are never posted again (`actions.retry_video`).
- An upload that may have gone live is `unverified`. Retrying it needs the owner's confirmation.
- Files are deleted only when every target is live, and only if the setting is on (`worker._settle`).
- Cancelling a scheduled video returns it to `ready`; it is not lost.

## Traps
- After a crash, renders restart, but an interrupted upload becomes `unverified` (`worker.recover`).
- A retry reuses sources, script and every finished part of the render. Changing the script, voice or style starts the render over (`pipeline._work_folder`).

Tests: `backend/tests/test_videos.py`.
