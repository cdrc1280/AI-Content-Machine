# How Offcam Studio works

One owner, one computer: you give a topic, and the studio writes, voices, cuts, renders and posts a faceless video to YouTube, Facebook and TikTok.

[Overview](#overview) · [Flows](#flows) · [Tokens](#tokens) · [How to use it](#how-to-use-it) · [Tech stack](#tech-stack) · [Where things are](#where-things-are)

## Overview

Two containers run from the same Docker image and share one `data` volume.

```mermaid
flowchart LR
    You([You, in the browser]) --> API
    subgraph PC[Your computer]
        API["api container<br/>FastAPI + React UI<br/>localhost:8765"]
        DB[("data volume<br/>studio.db, vault.key,<br/>videos, clip cache")]
        W["worker container<br/>render thread + publish thread"]
        API <--> DB
        DB <--> W
    end
    W --> C["Claude<br/>topics and scripts"]
    W --> E["Edge TTS<br/>voice"]
    W --> S["Pexels, Pixabay<br/>clips"]
    W --> P["YouTube, Facebook, TikTok<br/>uploads"]
```

- **api** serves the UI and saves what you ask for. It does no slow work. It also handles platform sign-in and the Test buttons.
- **worker** checks the database every 2 seconds. Four threads: one writes and renders, one runs the schedule and uploads, one plans seasons, draws and reads statistics, one sends Telegram messages. A long render never blocks posting.
- The database is the queue. There is no Redis or other broker.

## Flows

### 1. From topic to video

```mermaid
flowchart TD
    A[Create on Studio page] --> B{One video with a typed topic?}
    B -- Yes --> D[Use your topic as it is]
    B -- No --> C["Scout ranks new topics"]
    C --> R
    D --> R[Researcher collects claims with sources]
    R --> E[Scriptwriter]
    E --> V[Fact-checker and editor]
    V -- "Fixes, at most twice" --> E
    V -- Still failing --> N[You decide]
    V -- Approved --> T[Shot list and post text]
    T --> F[Edge TTS records each scene and the time of every word]
    F --> G[Pexels and Pixabay clips, or drawings by Claude]
    G --> H[FFmpeg adds style, captions and music]
    H --> I["landscape.mp4, portrait.mp4, thumbnail.jpg"]
    I --> J{Chosen mode}
    J -- Let me review it --> K[Ready for review]
    J -- Add to schedule --> L[Scheduled]
    J -- Publish right away --> M[Publishing]
```

- The vertical video is a shorter version with its own script, not a crop of the wide one. Both are written and checked together.
- If no clip matches, that scene gets a plain background and the video page shows a warning.
- Videos render one at a time.

### 2. Publishing

| Target | File sent |
|---|---|
| YouTube video, Facebook video | `landscape.mp4` (1920x1080) |
| YouTube Short, Facebook Reel, TikTok | `portrait.mp4` (1080x1920) |

Each video goes to every target that is **on** in Settings and **connected** on Connections. Every upload is labelled as AI-made.

| Upload result | Meaning | What to do |
|---|---|---|
| `published` | It is live | Nothing |
| `failed` | It did not go live | Retry. Only failed targets are sent again |
| `unverified` | The connection dropped or the app stopped, so it may be live | Check the platform first, then confirm the retry |

The video files are deleted only when every target is live and "delete after publishing" is on (off by default). The history stays.

### 3. Schedule

1. At each weekly slot, the worker posts the oldest scheduled video.
2. If none is waiting, it does nothing, unless you turned on creating a video for empty slots. That video **goes live without your review**.
3. A slot missed by more than 30 minutes, for example because the computer was off, is skipped.

The schedule is off until you turn it on. The default timezone is Asia/Manila.

### 4. Video statuses

`queued` → `producing` → `ready` or `scheduled` → `publishing` → `published`, `partial` or `failed`

`cancelled` is also possible. Cancelling a scheduled video returns it to `ready`. After a crash, an unfinished render starts again.

## Tokens

"Token" means two things here: **Claude usage**, which counts against your plan, and **sign-in tokens**, which give the studio access to a service.

### Claude usage: what spends it

A small team of roles writes each video. Their models, limits and prompts are in the `agents` folder, see [agents.md](modules/agents.md).

| Role | When | Calls per video |
|---|---|---|
| Scout | No topic, several videos, or a topic close to an earlier one | 0-2 per batch |
| Researcher | Always, except invented stories and shorts on a topic you already have sources for | 1, with web search |
| Scriptwriter | Always. Long videos: the plan and each chapter | 1 (long 6, film 11), plus up to 2 revisions |
| Fact-checker, Editor | After every version | 1-3 each |
| Scene writer, Metadata writer | Once the script is approved | 1 each (more shots, more calls) |
| Illustrator | Only with a drawn art style | 1 per scene |

So a normal one-minute video takes 6 calls, and 12 when it needs both revisions. Each video has a token budget and a plan use limit (Settings, Limits); it stops and asks you when one is used up.

- If Claude's answer does not have the right shape, it is asked once more, so a step can take 2 calls.
- **No Claude usage:** voice, clips, rendering, thumbnails, uploads, and every stage a retry finds already done.
- **Where it comes from:** your own Claude subscription, through the `claude -p` command. Calls count against your plan's normal limits. API keys are removed before each call, so it cannot bill the paid API.
- **See it:** Settings → Storage and usage → "Claude tokens, 7 days". The video page shows it per stage, the Dashboard and the Channel page per role. Calls that timed out have no known size, so your real usage can be a little higher.
- **Spend less:** type your own topic, make fewer videos, or pick a smaller model for scripts in Settings.

### Sign-in tokens and keys: where each comes from

| Name | Where you get it | Where it is kept | Used for |
|---|---|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | Run `claude setup-token` | `.env`, passed only to the worker | Topics and scripts |
| Pexels API key: `PEXELS_API_KEY` | [pexels.com/api](https://www.pexels.com/api/) (free) | `.env` | Finding clips |
| Pixabay API key: `PIXABAY_API_KEY` | [pixabay.com/api/docs](https://pixabay.com/api/docs/) (free) | `.env` | Finding clips when Pexels has too few |
| YouTube client ID and secret: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` | [Google Cloud credentials](https://console.cloud.google.com/apis/credentials) | `.env` | Signing in to Google |
| YouTube refresh token | Saved for you after "Connect YouTube" | Vault | Getting a short-lived access token for each upload |
| Facebook app ID and secret: `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET` | Your app on [developers.facebook.com](https://developers.facebook.com/apps/) | `.env` | Trading your user token for a Page token |
| Facebook user token | [Graph API Explorer](https://developers.facebook.com/tools/explorer/) | Not saved, used once | Connecting the Page |
| Facebook Page token | Saved for you after "Connect Page" | Vault | Uploading to the Page |
| TikTok client key and secret: `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` | Your app on [developers.tiktok.com](https://developers.tiktok.com/) | `.env` | Signing in to TikTok |
| TikTok refresh token | Saved for you after connecting; TikTok replaces it on every use | Vault | Getting a short-lived access token for each upload |
| Telegram bot token: `TELEGRAM_BOT_TOKEN` | [@BotFather](https://t.me/BotFather) | `.env` | Sending notifications |
| Studio session | Created when you sign in with your password | Browser cookie; only a hash in the database | Keeping you signed in for 14 days |

Edge TTS needs no key.

**Your own keys** are typed only into `.env`, never into the browser. The UI shows which ones are set, never their values.

**The vault** holds what the platforms hand the studio at sign-in. It is the `secrets` table in `studio.db`, encrypted with `vault.key`. If `vault.key` is lost, connect each platform again.

**Keep private:** `.env`, the `data` volume and any backup of it. Never commit or share them. If one leaks, revoke the keys at each service and create new ones.

## How to use it

### First start

You need Docker and the Claude Code command line, signed in to your plan.

```bash
claude setup-token              # prints your token
cp .env.example .env            # then paste the token after CLAUDE_CODE_OAUTH_TOKEN=
docker compose up -d --build
```

Open <http://localhost:8765> and choose a password of at least 10 characters. Use `localhost`, not `127.0.0.1`, or the YouTube sign-in will not return to your session.

### Connect services

Put the keys in `.env` (`.env.example` lists them) and run `docker compose up -d`. Then open each service you need on **Connections** and press **Test**. If you saved keys in the studio before they moved to `.env`, run `scripts/move-keys-to-env.sh` once.

- **Stock footage (required):** set `PEXELS_API_KEY` or `PIXABAY_API_KEY`. One is enough.
- **YouTube:**
  1. In Google Cloud, enable YouTube Data API v3 and create a *Web application* OAuth client.
  2. Add the redirect address `http://localhost:8765/api/connections/youtube/callback`.
  3. Set `YOUTUBE_CLIENT_ID` and `YOUTUBE_CLIENT_SECRET`, then press **Connect YouTube**.
- **Facebook Page:**
  1. Set `FACEBOOK_APP_ID` and `FACEBOOK_APP_SECRET`. Set `FACEBOOK_PAGE_ID` too if you manage more than one Page.
  2. In Graph API Explorer, create a user token with `pages_show_list`, `pages_read_engagement` and `pages_manage_posts`.
  3. Paste it and press **Connect Page**.
- **TikTok:**
  1. Set `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` and `TIKTOK_REDIRECT_URI`. The address must be an https page you own, exactly as set in your TikTok app.
  2. Press **Approve on TikTok**.
  3. Copy the full address TikTok sends you to, paste it, and press **Finish connecting**.

### Make a video

1. **Dashboard** is the first page: what needs you, what is running and what posts next.
2. On **Settings**, choose the language, a matching voice, the targets and who can see the posts.
3. On **Studio**, type a topic or leave it empty. Choose the format and its length, the mood, the pictures (stock footage or a drawn art style) and the number of videos (1-40).
4. Choose **Let me review it** for your first videos.
5. When it is ready, open it from the **Dashboard** or **Videos**. Watch it and check the facts in the script, then publish or schedule it.

For background music, put tracks in `music/`, or in `music/<style id>/` for one mood, then save their license in the Library. Tracks without one are not used.

### Daily commands

| Task | Command |
|---|---|
| Start, or apply a changed `.env` | `docker compose up -d` |
| Update after a code change | `docker compose up -d --build` |
| Stop (data is kept) | `docker compose down` |
| See what the worker is doing | `docker compose logs -f worker` |

Never run `docker compose down -v`: it deletes the `data` volume with your videos, keys and history. The backup command is in the [README](../README.md#good-to-know).

### If something goes wrong

| Problem | Fix |
|---|---|
| Compose says to run `claude setup-token` | `.env` is missing or its token is empty |
| A video fails with a "Claude Code" error | Read the message on the video page. If it is a sign-in error, create a new token, update `.env`, run `docker compose up -d`. If it is a plan limit, retry later |
| "Add PEXELS_API_KEY or PIXABAY_API_KEY", or any other missing key | Put it in `.env`, then run `docker compose up -d` |
| "Google sent no refresh token" | Remove the app's access in your Google account, then connect again |
| YouTube disconnects after about a week | Google ends sign-ins after 7 days while the OAuth app is in "Testing". Publish the app in Google Cloud, then reconnect |
| TikTok posts are private | Expected until TikTok audits your app |
| Forgotten password | Follow the reset step in [platform.md](modules/platform.md) |

## Tech stack

| Part | Uses |
|---|---|
| Backend | Python 3.12, FastAPI, Uvicorn, Pydantic, HTTPX |
| Database | SQLite in WAL mode, plain SQL |
| Security | Argon2 (password), Fernet from `cryptography` (vault) |
| AI writing | Claude Code CLI (`claude -p`) |
| Voice | Edge TTS, an unofficial service that could change |
| Video | FFmpeg, ASS subtitles, Inter font |
| Pictures | Pexels and Pixabay APIs, or drawings by Claude |
| Finding repeated topics | `fastembed`, on this computer |
| Publishing | YouTube Data API v3, Facebook Graph API v27, TikTok Content Posting API v2 |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Query, React Router |
| API types | Generated from the backend with `openapi-typescript` |
| Running it | Docker Compose |
| Checks | pytest, Ruff, mypy (backend); ESLint, TypeScript (frontend) |

## Where things are

| Path | What it holds |
|---|---|
| `backend/app/main.py` | The web server and its security rules |
| `backend/app/worker.py` | The render and publish loops |
| `agents/` | Models, limits and prompts of the writing roles |
| `backend/app/modules/agents/` | The writing roles and what they hand over |
| `backend/app/modules/content/` | Claude calls, formats, genres, finding repeated topics |
| `backend/app/modules/production/` | Voice, clips, captions, rendering |
| `backend/app/modules/publishing/` | One file per platform |
| `backend/app/modules/connections/` | Platform sign-in and the vault |
| `backend/app/modules/schedule/` | Weekly slots |
| `frontend/src/features/` | One folder per page area |
| `docs/modules/` | Rules and traps of each module |
