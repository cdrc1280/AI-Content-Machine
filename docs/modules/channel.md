# Channel: views, earning goals and cost

**Why:** shows what works, how far earning is, and how much of the Claude plan a video takes.
**UI:** Channel. **Code:** `backend/app/modules/{channel,costs}`, `frontend/src/features/channel`.

## Rules
- Numbers are read every 6 hours (`channel/stats.collect_due_stats`). Nothing feeds them back into topics yet.
- The pages show tokens and money really charged (`billed`). `plan_value_usd`, what the work would cost without the plan, is only used for the limit per video.

## Traps
- YouTube watch hours need the YouTube Analytics API turned on in the owner's Google Cloud project.
- YouTube raises its ad-revenue numbers on 1 February 2027 (`channel/queries.YOUTUBE_RAISE`).
- TikTok gives this app no view counts. Meta publishes no numbers for its program.

Tests: `backend/tests/test_assets.py` (the February 2027 date).
