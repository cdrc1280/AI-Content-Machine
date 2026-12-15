from typing import Literal
from zoneinfo import available_timezones

from pydantic import BaseModel, Field, field_validator

from app.modules.publishing.targets import Target

Voice = Literal[
    "en-US-JennyNeural",
    "en-US-GuyNeural",
    "en-GB-SoniaNeural",
    "en-GB-RyanNeural",
    "fil-PH-BlessicaNeural",
    "fil-PH-AngeloNeural",
]


class AppSettings(BaseModel):
    """Owner preferences, edited on the Settings and Schedule pages."""

    claude_model: Literal["haiku", "sonnet", "opus"] = "sonnet"
    language: Literal["English", "Filipino", "Taglish"] = "English"
    voice: Voice = "en-US-JennyNeural"
    music_volume: float = Field(0.12, ge=0, le=1)
    targets: list[Target] = Field(default_factory=lambda: list(Target))
    youtube_privacy: Literal["public", "unlisted", "private"] = "public"
    delete_after_publish: bool = False
    burn_captions: bool = True
    # Claude's work is covered by the plan; the cap still stops one video from eating a week of it.
    budget_cap_usd: float = Field(5, gt=0, le=500)
    # What the writing team may read and write for one video, without cached context.
    token_budget: int = Field(400_000, ge=20_000, le=5_000_000)
    review_first_videos: bool = True
    keep_work_days: int = Field(7, ge=0, le=90)
    timezone: str = "Asia/Manila"
    schedule_enabled: bool = False
    create_when_empty: bool = False

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value: str) -> str:
        if value not in available_timezones():
            raise ValueError("Unknown timezone")
        return value
