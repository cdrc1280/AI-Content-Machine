# Series: a season that holds together

**Why:** episodes must follow from each other and make people want the next one.
**UI:** Series. **Code:** `backend/app/modules/series`, `frontend/src/features/series`.

## Rules
- Claude plans the whole season first. A plan with a missing hook is refused (`planner.season_problems`).
- Every episode before the finale ends on its cliffhanger, word for word, in every format. The next one picks it up in its first scene (`cliffhanger.cliffhanger_problems`).
- Episodes are made in order. Each gets the bible, all earlier summaries and the open threads (`story.story_for`).
- An episode with a video can no longer be replanned.
- Nothing publishes a whole season at once unless the owner picks that mode.

## Traps
- An invented series skips research, but claims about the real world are still checked.
- The narrator's look is a stored drawing, so editing the narrator does not change a running series.

Tests: `backend/tests/test_series.py`.
