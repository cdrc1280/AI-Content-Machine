"""Records notices in the same transaction as the change they report. The worker delivers them to Telegram."""

import sqlite3
from datetime import datetime, timedelta

from app.modules.connections.keys import EnvKey, get_key
from app.modules.connections.vault import Secret
from app.modules.notifications import telegram
from app.modules.notifications.schemas import Notice, NoticeKind, Notices, Preferences, TelegramState
from app.shared.clock import now, now_iso
from app.shared.db import connect
from app.shared.errors import StepFailed

KEEP = 200
# After a long time offline, old news is not worth a burst of messages.
TELEGRAM_MAX_AGE = timedelta(hours=6)


def notify(conn: sqlite3.Connection, kind: NoticeKind, title: str, body: str, video_id: int | None = None) -> None:
    wanted = _preferences(conn)
    in_studio = kind in wanted.studio
    to_telegram = kind in wanted.telegram and _telegram_saved(conn)
    if not in_studio and not to_telegram:
        return
    conn.execute(
        "INSERT INTO notifications (kind, title, body, video_id, in_studio, telegram, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (kind, title, body, video_id, in_studio, "pending" if to_telegram else "off", now_iso()),
    )
    conn.execute("DELETE FROM notifications WHERE id <= (SELECT MAX(id) FROM notifications) - ?", (KEEP,))


def deliver_next() -> bool:
    """Sends one waiting notice. Raises TelegramBusy, leaving it waiting, when a later try can work."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM notifications WHERE telegram = 'pending' ORDER BY id LIMIT 1").fetchone()
    if row is None:
        return False
    outcome, error = "sent", None
    if now() - datetime.fromisoformat(row["created_at"]) > TELEGRAM_MAX_AGE:
        outcome = "expired"
    else:
        try:
            telegram.send(f"{row['title']}\n{row['body']}")
        except StepFailed as e:
            outcome, error = "failed", str(e)
    with connect() as conn:
        conn.execute(
            "UPDATE notifications SET telegram = ?, telegram_error = ? WHERE id = ?", (outcome, error, row["id"])
        )
    return True


def list_notices(limit: int) -> Notices:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM notifications WHERE in_studio ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        unread = conn.execute("SELECT COUNT(*) FROM notifications WHERE in_studio AND NOT read").fetchone()[0]
    return Notices(unread=unread, items=[Notice(**{k: r[k] for k in Notice.model_fields}) for r in rows])


def mark_read(up_to: int) -> None:
    """Only what the owner has seen: a notice that arrived meanwhile stays unread."""
    with connect() as conn:
        conn.execute("UPDATE notifications SET read = 1 WHERE id <= ?", (up_to,))


def clear_notices() -> None:
    with connect() as conn:
        conn.execute("UPDATE notifications SET in_studio = 0 WHERE telegram = 'pending'")
        conn.execute("DELETE FROM notifications WHERE telegram != 'pending'")


def load_preferences() -> Preferences:
    with connect() as conn:
        return _preferences(conn)


def save_preferences(preferences: Preferences) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO notification_preferences VALUES (1, ?)", (preferences.model_dump_json(),)
        )


def telegram_state() -> TelegramState:
    with connect() as conn:
        last = conn.execute(
            "SELECT telegram_error FROM notifications WHERE telegram IN ('sent', 'failed')"
            " ORDER BY id DESC LIMIT 1"
        ).fetchone()
    connected = telegram.is_connected()
    return TelegramState(
        token_set=get_key(EnvKey.TELEGRAM_BOT_TOKEN) is not None,
        connected=connected,
        last_error=last["telegram_error"] if last and connected else None,
    )


def _preferences(conn: sqlite3.Connection) -> Preferences:
    row = conn.execute("SELECT body FROM notification_preferences").fetchone()
    return Preferences.model_validate_json(row["body"]) if row else Preferences()


def _telegram_saved(conn: sqlite3.Connection) -> bool:
    chat = conn.execute("SELECT 1 FROM secrets WHERE name = ?", (Secret.TELEGRAM_CHAT_ID,)).fetchone()
    return chat is not None and get_key(EnvKey.TELEGRAM_BOT_TOKEN) is not None
