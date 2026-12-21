# Offcam Studio

Makes short faceless videos from a topic and publishes them to YouTube, Facebook and TikTok. It runs on your own computer and uses your Claude subscription to write the scripts.

Claude researches, writes and checks the script → Edge TTS records the voice → stock clips or drawings supply the pictures → FFmpeg renders a wide and a vertical video → you review, schedule or publish.

## Set up

You need Docker and the [Claude Code](https://claude.com/claude-code) command line, signed in to your plan.

1. Create a token for the studio and keep it private:
   ```bash
   claude setup-token
   cp .env.example .env    # then paste the token and your platform keys into .env
   ```
2. Start it:
   ```bash
   docker compose up -d --build
   ```
3. Open http://localhost:8765 and choose a password.
4. On **Connections**, check that your Pexels or Pixabay key is set and connect the platforms you use.
5. On **Studio**, create a video with "Let me review it".

Scripts use your plan's normal limits. Use the studio only for yourself: Anthropic does not allow serving other people through a personal plan.

## Good to know

- Every upload is labelled as AI-made, as the platforms require.
- The schedule is off until you turn it on, and the computer must be running at posting times.
- For background music, put tracks in `music/` and save their license in the Library.
- Back up your data: `docker run --rm -v ai-content-machine_data:/data -v "$PWD":/out alpine tar czf /out/studio-backup.tgz /data`. The backup contains your platform sign-ins, so store it safely.

## Develop

```bash
scripts/setup-git-hooks.sh       # once per clone
cd backend && uv sync            # Python tools
cd frontend && npm ci            # UI tools
scripts/check.sh --all           # format, lint, types and tests
scripts/dev.sh                   # hot reload for everything: http://localhost:5174
```

How it all works, including tokens: [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md). Structure and rules: [CLAUDE.md](CLAUDE.md), [docs/modules](docs/modules/README.md).
