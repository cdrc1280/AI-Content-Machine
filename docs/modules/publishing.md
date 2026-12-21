# Publishing: uploads, sign-in and schedule

**Why:** each finished video goes to every platform once, at the right time, honestly labelled.
**UI:** Connections, Schedule. **Code:** `backend/app/modules/{publishing,connections,schedule}`.

## Platforms
| Target | API | AI flag | Good to know |
|---|---|---|---|
| YouTube, Shorts | Data API v3, resumable | `containsSyntheticMedia` | Also sets thumbnail and style playlist |
| Facebook video | Graph v27 | `is_ai_generated`, set just after upload | If that step fails, the owner gets a warning to set it by hand |
| Facebook Reel | Graph v27 `video_reels` | `is_ai_generated` | |
| TikTok | Content Posting API | `is_aigc` | Private posts only until TikTok audits the app |

## Rules
- Title and text are fitted per platform, with chapters, sources and credits (`text.post_text`). Credits are never cut off.
- A busy server is asked again, except on requests that post or carry a file (`http.call`).
- `publications.ai_label` says whether the platform took the AI label.
- A drop on the request that makes a post live is `PublishUncertain`, never a plain failure (`http.call`).
- The owner's keys come only from `.env` (`connections/keys.py`, passed on by `compose.yaml`). The API says which are set, never their values, and accepts none.
- Tokens that platforms issue at sign-in are encrypted with `data/vault.key` (`connections/vault.py`).
- A slot runs once and is skipped if missed by more than 30 minutes (`slots.run_due_slot`).
- The schedule starts switched off. Creating a video for an empty slot without review is a separate switch, also off.

## Traps
- TikTok replaces its refresh token on every use.
- Losing `vault.key` means connecting every platform again.

Tests: `backend/tests/test_publishing.py`, `test_schedule.py`, `test_connections.py`.
