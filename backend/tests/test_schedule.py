from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.modules.schedule.schemas import Slot
from app.modules.schedule.slots import run_due_slot, save_slots
from app.modules.settings.schemas import AppSettings
from app.modules.settings.store import save_settings
from app.modules.videos.queries import get_video
from app.modules.videos.schemas import VideoStatus
from app.shared.db import connect

MANILA = ZoneInfo("Asia/Manila")
MONDAY_8 = datetime(2026, 12, 14, 8, 0, tzinfo=MANILA)


@pytest.fixture(autouse=True)
def one_slot(connected: None) -> None:
    save_settings(AppSettings(schedule_enabled=True))
    save_slots([Slot(weekday=0, time="08:00")])


def add_scheduled() -> int:
    with connect() as conn:
        row = conn.execute(
            "INSERT INTO videos (topic, style_id, duration, mode, status, created_at, updated_at)"
            " VALUES ('t', 'nature_epic', 60, 'schedule', 'scheduled', '', '')"
        )
    return int(row.lastrowid or 0)


def test_a_slot_publishes_the_oldest_scheduled_video_once() -> None:
    first, second = add_scheduled(), add_scheduled()
    assert run_due_slot(MONDAY_8)
    assert run_due_slot(MONDAY_8.replace(minute=5)) is None
    assert get_video(first).status is VideoStatus.PUBLISHING
    assert get_video(second).status is VideoStatus.SCHEDULED


def test_a_slot_missed_by_over_30_minutes_is_skipped() -> None:
    add_scheduled()
    assert run_due_slot(MONDAY_8.replace(minute=29)) is not None
    assert run_due_slot(MONDAY_8.replace(day=21, minute=31)) is None


def test_nothing_posts_while_the_schedule_is_off() -> None:
    save_settings(AppSettings(schedule_enabled=False))
    add_scheduled()
    assert run_due_slot(MONDAY_8) is None


def test_an_empty_queue_only_creates_a_video_when_asked() -> None:
    assert run_due_slot(MONDAY_8) == "nothing to post"
    save_settings(AppSettings(schedule_enabled=True, create_when_empty=True))
    assert run_due_slot(MONDAY_8.replace(day=21)) == "creating a new video"
