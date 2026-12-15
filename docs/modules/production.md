# Production: script, voice, clips and rendering

**Why:** one topic becomes a 1920x1080 video, a 1080x1920 video and a thumbnail, without paid services beyond the Claude plan.
**Code:** `backend/app/modules/{facts,content,looks,production,licenses,costs}`.

## Steps
1. **Script:** the team in [agents.md](agents.md) researches, writes, checks and plans the shots.
2. **Budget:** `costs/budget.estimate` against the cap.
3. **Voice:** `voice.speak` (Edge TTS) saves each scene and the real time of every word.
4. **Pictures:** with an art style, `looks/artist` draws each scene as SVG. Otherwise `stock.find_clips` tries Pexels, then Pixabay, then broader searches. No match gives a plain background and a warning.
5. **Render:** `ffmpeg.segment` cuts each shot; `ffmpeg.finish` adds the look, narrator, captions, music and loudness.

## Rules
- Claude runs without project files, and with web search only for the researcher, and gets only the plan token from the environment, so nothing else can be billed. Work stops if the account has usage credits on (`claude.claude_cli`).
- Nothing with an open claim is rendered.
- No license, no use: footage, music and fonts pass `licenses/store.require_license`.
- Drawings are untrusted: `looks/svg.clean` keeps only shapes.
- Claude's work is covered by the plan, so its value is logged as unbilled (`costs/ledger.py`).
- Art styles and genres are data: `content/styles.json`, `content/genres.json`.

## Traps
- Edge TTS is an unofficial service and can change. Only `voice.py` knows about it.
- Clip cache: least recently used clips are deleted above 2 GB.
- Music comes only from `music/` or `music/<style id>/`. A track is used only after its license is saved in the Library.

Tests: `backend/tests/test_content.py`, `test_assets.py`, `test_render.py` (needs FFmpeg).
