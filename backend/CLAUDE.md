# Backend

Reference module: `app/modules/videos`.

| File in a module | Holds |
|---|---|
| `router.py` | Endpoints under `/api`, owner-only by default (`app/main.py`) |
| `schemas.py` | Pydantic input and output, enums |
| `actions.py` / `queries.py` | Writes / reads |

- **Flow:** `POST /batches` → worker `expand_batch` (topics) → `produce_next` (`videos/production.py`: research, script, fact-check, budget, render) → `publish_next` (one target at a time) → `_settle`.
- The worker has four threads: one renders, one runs the schedule and uploads, one plans seasons, draws and reads statistics, one sends Telegram messages. `worker.lock` stops a second worker, because two would post twice.
- **Migrations:** add `app/migrations/NNN_<name>.sql`; never edit one that shipped. Statements end with `;` at the end of a line.
- Reading every row of `UPDATE ... RETURNING` is what commits it: use `fetchall()`.
- **Uploads:** send requests through `publishing/http.call`. Pass `commits=True` on the request that makes a post live, so a dropped connection becomes `PublishUncertain`.
- **Notices:** call `notify(conn, NoticeKind…, title, body, video_id)` in the same transaction as the change it reports.
- TikTok refresh tokens change on every use. Always save the new one (`tiktok._token`).
- Script text goes into subtitles only through `captions._clean`.
