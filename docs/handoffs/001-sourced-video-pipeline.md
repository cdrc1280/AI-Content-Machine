# 001 - Sourced video pipeline
Status: built, first real video not made yet
## Goal
One click turns a topic into an original, fact-checked, licensed and labelled video. The owner's brief of 2026-12-15 is the source.
## Context
- The brief names Laravel, Inertia and shadcn/ui. It also says to match the repo when they differ, so this stays FastAPI, SQLite and React with the vertical slices we have (brief, Engineering).
- Claude runs through `claude -p` on the subscription. Headless `WebSearch` with `--json-schema` was tried on 2026-12-15 and returned a claim with a source URL.
- The AI flag stays on for every upload (CLAUDE.md). The stored AI-usage record explains the flag; it never turns it off.
- An owner clicking Publish counts as a review. Automatic publishing does not.
- No provider is paid today, so cost is logged as 0 until one is added.

## Phase 1 - Topic to YouTube, with sources
Risk: high (changes what is allowed to publish)
Scope: `migrations/002_*.sql`, `content/` (new `research.py`, `factcheck.py`; `claude.py` gains allowed tools), `production/` (`pipeline.py`, `stock.py`, `music.py`), `videos/`, `schedule/slots.py`, `worker.py`, `features/videos/`. Copy the patterns in `videos`.
- [x] Sources are stored with the video, and the script is written from them
- [x] Every factual claim maps to a stored source; an unsupported claim stops the video before rendering until the owner resolves it
- [x] A topic too close to an earlier video is rejected, including a single typed topic
- [x] Music with no stored license is never used; each stock clip's source and license is stored with the video
- [x] The first 5 videos cannot publish automatically, from Publish mode or from a slot; a setting turns this off
- [x] A retry resumes after the last finished step
- [x] Every upload carries the AI flag, whatever the usage record says
- [ ] One video goes from topic to YouTube as private (manual)
Result:

## Phase 2 - Cost, style, subtitles, thumbnails
Risk: low
- [x] Usage log per provider call, with totals per video, series and month; a render over the cap is blocked
- [x] Style presets with technique, palette, line, light, framing and background; preview frame (needs an image generator)
- [x] SRT and VTT export; three thumbnails per video with the choice stored
- [x] Long formats (8-15 min) and chapters; retention period for intermediate files

## Phase 3 - Series engine
Risk: low
- [x] Series bible, editable season outline, earlier summaries and open threads passed to each episode
- [x] An episode before the finale without a cliffhanger is rejected

## Phase 4 - Avatar, voices, platforms, analytics
Risk: high (consent, uploads)
- [x] Avatar locked per series; a cloned voice is blocked without a consent record
- [x] Separate metadata per platform; check the existing TikTok and Facebook adapters against the brief
- [x] Monetization progress per channel on the dashboard

## Result (2026-12-15)
- Merged and migrated. A copy of the database from before migration 003 is in the data volume: `/data/studio-before-003.db`.
- Extended with the seven writing roles: [agents.md](../modules/agents.md).
- Not done: a real Claude run and the first private upload. The roles were tested only with stand-in answers.
- Open: no voice cloning service; Edge TTS terms for earning channels are unconfirmed.
