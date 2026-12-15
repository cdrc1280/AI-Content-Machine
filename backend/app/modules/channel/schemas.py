from pydantic import BaseModel

from app.modules.publishing.targets import Target


class ChannelTotals(BaseModel):
    followers: int | None = None
    watch_hours_year: int | None = None
    shorts_views_90d: int | None = None


class Goal(BaseModel):
    label: str
    now: int | None  # None when the platform gave no number
    needed: int


class Program(BaseModel):
    """One way to earn. `goals` are all needed; `either` lists goals where one is enough."""

    platform: str
    name: str
    goals: list[Goal]
    either: list[Goal]
    reached: bool
    note: str


class TopPost(BaseModel):
    video_id: int
    title: str
    target: Target
    url: str | None
    views: int
    likes: int | None
    comments: int | None


class DayViews(BaseModel):
    day: str
    views: int


class Channel(BaseModel):
    programs: list[Program]
    problems: list[str]
    updated_at: str | None
    total_views: int
    days: list[DayViews]
    top: list[TopPost]
