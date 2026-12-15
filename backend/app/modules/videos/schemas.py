from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator

from app.modules.content.catalog import known_style
from app.modules.content.formats import Format, check_duration
from app.modules.content.schemas import Script
from app.modules.facts.schemas import Claim, Source
from app.modules.licenses.schemas import Asset
from app.modules.publishing.schemas import PublicationStatus
from app.modules.publishing.targets import Target


class VideoStatus(StrEnum):
    QUEUED = "queued"
    PRODUCING = "producing"
    NEEDS_REVIEW = "needs_review"  # stopped before rendering, see Hold
    READY = "ready"  # rendered, waiting for the owner
    SCHEDULED = "scheduled"  # rendered, waiting for the next slot
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    PARTIAL = "partial"  # live on some targets, failed on others
    FAILED = "failed"
    CANCELLED = "cancelled"


class Mode(StrEnum):
    REVIEW = "review"
    PUBLISH = "publish"
    SCHEDULE = "schedule"


class Hold(StrEnum):
    """Why a video waits for a decision before rendering."""

    CLAIMS = "claims"
    CRITIC = "critic"
    BUDGET = "budget"
    TOKENS = "tokens"


class StageStatus(StrEnum):
    WAITING = "waiting"
    RUNNING = "running"
    DONE = "done"
    SKIPPED = "skipped"
    STOPPED = "stopped"  # the owner decides
    FAILED = "failed"


class Problem(StrEnum):
    TIMEOUT = "timeout"
    INVALID_ANSWER = "invalid_answer"
    BUDGET = "budget"
    FACT_CHECK = "fact_check"
    CRITIC_LIMIT = "critic_limit"
    OTHER = "other"


class Stage(BaseModel):
    name: Literal["research", "script", "fact_check", "edit", "scenes", "metadata", "render"]
    status: StageStatus
    tokens: int
    value_usd: float
    note: str | None  # what happened and what to do next
    problem: Problem | None


class NewBatch(BaseModel):
    prompt: str | None = Field(None, max_length=1000)
    count: int = Field(1, ge=1, le=40)
    style_id: Annotated[str, AfterValidator(known_style)]
    format: Format = Format.STANDARD
    duration: int = 60
    # With an art style the scenes are drawn; without one they are stock footage.
    art_style_id: int | None = None
    avatar_look_id: int | None = None
    mode: Mode = Mode.REVIEW

    @model_validator(mode="after")
    def fits_format(self) -> Self:
        check_duration(self.format, self.duration)
        return self


class Created(BaseModel):
    id: int


class Publication(BaseModel):
    target: Target
    status: PublicationStatus
    url: str | None
    error: str | None
    ai_label: bool | None  # whether the platform accepted the AI label; None until uploaded


class Event(BaseModel):
    level: str
    message: str
    at: str


class VideoSummary(BaseModel):
    id: int
    topic: str
    title: str | None
    style_id: str
    format: Format
    duration: int
    mode: Mode
    status: VideoStatus
    step: str | None
    progress: int
    error: str | None
    has_files: bool
    created_at: str
    publications: list[Publication]


class Chapter(BaseModel):
    title: str
    start: float


class AiUse(BaseModel):
    """What in this video a machine made. This is why every upload carries the AI label."""

    script: str
    voice: str
    pictures: str | None
    narrator: str | None


class EpisodeOf(BaseModel):
    series_id: int
    series: str
    number: int


class Cost(BaseModel):
    spent_usd: float
    estimate_usd: float | None  # until the video is rendered
    cap_usd: float
    tokens: int
    token_budget: int


class VideoDetail(VideoSummary):
    script: Script | None
    events: list[Event]
    hold: Hold | None
    angle: str | None
    episode_of: EpisodeOf | None
    sources: list[Source]
    claims: list[Claim]
    assets: list[Asset]
    ai_use: AiUse | None
    chapters: list[Chapter]
    cost: Cost
    stages: list[Stage]
    editor_notes: list[str]  # what the editor still wants, while the owner decides
    draft: list[str]  # the narration so far, until the script is finished
    thumbnail: int
    thumbnails: int
    subtitles: list[str]


class Metadata(BaseModel):
    """What the owner can still change before publishing. The limits are the platforms' own."""

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    description: str = Field(max_length=4000)
    tags: list[str] = Field(max_length=30)
    tiktok_caption: str = Field(max_length=2200)
    facebook_caption: str = Field(max_length=5000)


class BudgetCap(BaseModel):
    cap_usd: float = Field(gt=0, le=500)


class TokenBudget(BaseModel):
    tokens: int = Field(ge=20_000, le=5_000_000)


class ThumbnailChoice(BaseModel):
    number: int = Field(ge=1, le=3)


class BatchState(BaseModel):
    id: int
    prompt: str | None
    count: int
    status: str
    error: str | None


class VideoPage(BaseModel):
    videos: list[VideoSummary]
    total: int
    pending_batches: list[BatchState]


class RetryRequest(BaseModel):
    # True only after the owner has checked that an unverified upload is not live.
    include_unverified: bool = False
