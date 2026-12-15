# Modules

Request flow: page → `features/<x>/api.ts` → `/api` router → action or query → SQLite. Slow work is picked up by `backend/app/worker.py`.

| Doc | Covers | What it does |
|---|---|---|
| [videos.md](videos.md) | `videos`, `worker.py`, Studio and Videos pages | Batches, video statuses, cancel, retry, delete |
| [production.md](production.md) | `facts`, `content`, `production` | Sources, formats, voice, pictures, rendering |
| [publishing.md](publishing.md) | `publishing`, `connections`, `schedule` | Uploads, platform sign-in, key vault, weekly slots |
| [profile.md](profile.md) | `profile`, `notifications`, Profile page and bell | Owner and channel details, notices, Telegram, signed-in devices |
| [dashboard.md](dashboard.md) | frontend only | The first page: one tile for each thing that matters |
| [agents.md](agents.md) | `agents` | The seven writing roles, their limits and stages |
| [series.md](series.md) | `series` | Season plans, cliffhangers, what each episode knows |
| [library.md](library.md) | `looks`, `voices`, `licenses` | Art styles, narrators, recorded voices, music licenses |
| [channel.md](channel.md) | `channel`, `costs` | Views, earning goals, what videos take |
| [platform.md](platform.md) | `auth`, `settings`, `system`, `shared` | Password, preferences, storage, database |
