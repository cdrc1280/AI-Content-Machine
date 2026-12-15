# Platform: password, settings, storage and database

**UI:** sign-in, Settings. **Code:** `backend/app/modules/{auth,settings,system}`, `backend/app/shared`, `backend/app/main.py`.

## Rules
- One owner, no default password: the first visit sets it. Five wrong tries lock sign-in for 5 minutes.
- Every `/api` route except `/api/auth/*` needs the session cookie (`main.create_app`).
- Only `localhost` and `127.0.0.1` are accepted as hosts, and writes from other sites are refused.
- Settings are one validated JSON record (`settings/schemas.AppSettings`). A new setting needs a default.

## Traps
- SQLite runs in WAL mode, which fails on a Windows drive mounted in Docker. Data therefore lives in the `data` volume.
- Forgotten password: `docker compose exec api python -c "import sqlite3; c = sqlite3.connect('/data/studio.db'); c.execute('DELETE FROM sessions'); c.execute('DELETE FROM owner'); c.commit()"`, then set a new one in the browser.

Tests: `backend/tests/test_auth.py`.
