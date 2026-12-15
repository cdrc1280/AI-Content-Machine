from enum import StrEnum

from pydantic import BaseModel, Field


class NoticeKind(StrEnum):
    READY = "ready"
    LIVE = "live"
    UPLOAD_PROBLEM = "upload_problem"
    FAILED = "failed"
    SLOT_EMPTY = "slot_empty"


class Preferences(BaseModel):
    """Which events are reported, per place."""

    studio: list[NoticeKind] = Field(default_factory=lambda: list(NoticeKind))
    telegram: list[NoticeKind] = Field(default_factory=lambda: list(NoticeKind))


class TelegramState(BaseModel):
    connected: bool
    last_error: str | None


class Notice(BaseModel):
    id: int
    kind: NoticeKind
    title: str
    body: str
    video_id: int | None
    read: bool
    created_at: str


class Notices(BaseModel):
    unread: int
    items: list[Notice]


class BotToken(BaseModel):
    token: str = Field(max_length=200)


class BotLink(BaseModel):
    """Opening `url` and pressing Start sends `command`, which proves the chat belongs to the owner."""

    bot: str
    url: str
    command: str
