# Commands and testing

- **Once per change:** `scripts/check.sh [pytest args]` from the repo root. It checks only the side that changed and prints a short summary.
- Backend, from `backend/`: `uv run pytest -q -k <name>` · `uv run ruff check .` · `uv run mypy app`.
- Frontend, from `frontend/`: `npm run types` · `npm run lint` · `npm run build`.
- **After changing a route or API model:** `npm run api` in `frontend/` regenerates `schema.d.ts`.
- Rendering needs FFmpeg: `docker build --target test .` runs every test, including the render test.
- Run the app: `docker compose up -d --build`, then http://localhost:8765. With hot reload: `scripts/dev.sh`, then http://localhost:5174 (same data; Ctrl+C returns to the normal studio).
- Tests never reach real platforms or Claude: patch `worker.publish`, `write_script`, or use `httpx.MockTransport`.
- Test the rules, not the framework. Name each test after the rule it proves.
