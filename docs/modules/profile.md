# Profile and notifications

**UI:** Profile page (Details, Notifications, Security), bell in the menu. **Code:** `backend/app/modules/{profile,notifications}`, devices in `auth`, `frontend/src/features/{profile,notifications}`.

## Rules
- Claude sees only channel name, focus, audience and tone (`agents/context.channel`). Name, contact details, bio and links never leave the studio.
- The photo is cropped to 320 px in the browser. The server checks the file itself and accepts only JPG, PNG and WebP up to 2 MB.
- A notice is written in the same transaction as the change it reports, only for the places turned on for that event. The newest 200 are kept.
- Telegram accepts only the chat that sent the one-time `/start <code>`, because anyone can message a bot.
- A Telegram message waits while Telegram is unreachable and is dropped after 6 hours.

## Traps
- The bot token is part of every Telegram URL. Never log the URL or an `httpx` error text (`telegram._call`).
- The pending connection lives in the API's memory. After a restart, the owner pastes the token again.

Tests: `backend/tests/test_profile.py`, `test_notifications.py`, `test_auth.py`.
