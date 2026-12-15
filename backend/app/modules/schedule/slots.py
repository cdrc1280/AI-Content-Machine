"""Weekly posting slots. Each slot runs once, even after a restart."""

import sqlite3
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.modules.content.catalog import styles
from app.modules.notifications.schemas import NoticeKind
from app.modules.notifications.store import notify
from app.modules.schedule.schemas import Schedule, Slot
from app.modules.settings.schemas import AppSettings
from app.modules.settings.store import load_settings
from app.modules.videos.actions import queue_publications
from app.modules.videos.schemas import Mode, VideoStatus
from app.shared.clock import now, now_iso
from app.shared.db import connect, transaction
from app.shared.errors import RuleViolation

# A slot missed by more than this (PC was off) is skipped rather than posted late.
GRACE = timedelta(minutes=30)


def get_schedule() -> Schedule:
    with connect() as conn:
        rows = conn.execute("SELECT weekday, time FROM schedule_slots ORDER BY weekday, time").fetchall()
        waiting = conn.execute("SELECT COUNT(*) FROM videos WHERE status = 'scheduled'").fetchone()[0]
    slots = [Slot(**dict(r)) for r in rows]
    settings = load_settings()
    upcoming = _next(slots, settings) if settings.schedule_enabled else None
    return Schedule(slots=slots, waiting=waiting, next_slot=upcoming)


def save_slots(slots: list[Slot]) -> None:
    with transaction() as conn:
        conn.execute("DELETE FROM schedule_slots")
        conn.executemany(
            "INSERT OR IGNORE INTO schedule_slots VALUES (?, ?)", [(s.weekday, s.time) for s in slots]
        )


def run_due_slot(at: datetime | None = None) -> str | None:
    """Publishes the oldest scheduled video for a due slot. Returns what happened, if a slot was due."""
    settings = load_settings()
    if not settings.schedule_enabled:
        return None
    local = (at or now()).astimezone(ZoneInfo(settings.timezone))
    for slot in get_schedule().slots:
        due = _occurrence(local, slot)
        if not due <= local < due + GRACE:
            continue
        with transaction() as conn:
            key = due.strftime("%Y-%m-%d %H:%M")
            claimed = conn.execute(
                "INSERT OR IGNORE INTO slot_runs VALUES (?, 'nothing to post', ?)", (key, now_iso())
            ).rowcount
            if not claimed:
                continue
            video = conn.execute(
                "SELECT id FROM videos WHERE status = ? ORDER BY id LIMIT 1", (VideoStatus.SCHEDULED,)
            ).fetchone()
            if video:
                try:
                    queue_publications(conn, video["id"])
                    outcome = f"publishing video {video['id']}"
                except RuleViolation as e:
                    outcome = str(e)
                    notify(conn, NoticeKind.UPLOAD_PROBLEM, "Scheduled video not published", outcome, video["id"])
            elif settings.create_when_empty:
                _create(conn, local)
                outcome = "creating a new video"
            else:
                outcome = "nothing to post"
                notify(
                    conn,
                    NoticeKind.SLOT_EMPTY,
                    "Nothing to post",
                    f"No video was waiting for the {slot.time} slot.",
                )
            conn.execute("UPDATE slot_runs SET outcome = ? WHERE slot_key = ?", (outcome, key))
            return outcome
    return None


def _create(conn: sqlite3.Connection, local: datetime) -> None:
    """Rotates the art style by day so the channel does not repeat itself."""
    ids = list(styles())
    style = ids[(local.toordinal() * 2 + (local.hour >= 12)) % len(ids)]
    conn.execute(
        "INSERT INTO batches (prompt, count, style_id, duration, mode, created_at) VALUES (NULL, 1, ?, 60, ?, ?)",
        (style, Mode.PUBLISH, now_iso()),
    )


def _occurrence(local: datetime, slot: Slot) -> datetime:
    """The most recent time this slot came up, today or within the past week."""
    hour, minute = map(int, slot.time.split(":"))
    day = local - timedelta(days=(local.weekday() - slot.weekday) % 7)
    due = day.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return due if due <= local else due - timedelta(days=7)


def _next(slots: list[Slot], settings: AppSettings) -> str | None:
    local = now().astimezone(ZoneInfo(settings.timezone))
    times = [_occurrence(local, s) + timedelta(days=7) for s in slots]
    return min(times).isoformat() if times else None
