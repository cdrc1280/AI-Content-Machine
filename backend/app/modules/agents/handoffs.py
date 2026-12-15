"""What the roles pass to each other. Every answer is validated against these before the next role sees it."""

from collections.abc import Iterable
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.content.schemas import EpisodeNotes
from app.modules.facts.schemas import ClaimStatus, WebAddress


class Candidate(BaseModel):
    topic: str = Field(min_length=1, max_length=300, description="One sentence naming the specific subject")
    angle: str = Field(min_length=1, max_length=300, description="What makes this telling different")


class Shortlist(BaseModel):
    candidates: list[Candidate] = Field(min_length=1, description="Best first")


class Pick(Candidate):
    """Scout to researcher. The score is how close the nearest earlier video is, from 0 to 1."""

    dedupe_score: float = Field(ge=0, le=1)


class Repeats(BaseModel):
    repeats: bool = Field(description="True only when an earlier video already tells all of this")


class FoundClaim(BaseModel):
    text: str = Field(min_length=1, description="One fact in one sentence")
    source_url: WebAddress = Field(description="The page that states it. Only a page you opened or found.")
    source_title: str = Field(min_length=1)
    published_at: str | None = Field(None, description="Date on the page as YYYY-MM-DD, YYYY-MM or YYYY, or null")
    excerpt: str = Field(min_length=10, max_length=600, description="The sentences that state it, word for word")


class Research(BaseModel):
    angle: str = Field(min_length=1, description="The distinct angle of this video in one sentence")
    claims: list[FoundClaim] = Field(min_length=3)


class Track(StrEnum):
    MAIN = "main"
    SHORT = "short"


class Segment(BaseModel):
    id: int = Field(ge=1)
    text: str = Field(min_length=1, description="What the narrator says")
    claim_ids: list[int] = Field(description="Ids of the claims this segment rests on")
    track: Track = Field(Track.MAIN, description="main, or short for the standalone vertical version")
    chapter: str = Field("", description="Leave empty")


class Written(BaseModel):
    """The first version of a script of one or two minutes."""

    title: str = Field(min_length=1, max_length=100)
    summary: str = Field(min_length=1, description="What the video tells, in 2 sentences")
    segments: list[Segment] = Field(min_length=2)
    episode: EpisodeNotes | None = None


class Draft(Written):
    """Scriptwriter to fact-checker, editor and scene writer. A revision is a new version."""

    version: int = 1

    def track(self, track: Track) -> list[Segment]:
        return [s for s in self.segments if s.track is track]

    @property
    def tracks(self) -> list[list[Segment]]:
        return [t for t in (self.track(Track.MAIN), self.track(Track.SHORT)) if t]


class ChapterPlan(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    covers: str = Field(min_length=1, description="What this chapter tells")
    claim_ids: list[int] = Field(description="The claims it uses")


class LongPlan(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    summary: str = Field(min_length=1, description="What the video tells, in 3 sentences")
    chapters: list[ChapterPlan] = Field(min_length=3)
    episode: EpisodeNotes | None = None


class ChapterText(BaseModel):
    segments: list[Segment] = Field(min_length=2)


class Result(BaseModel):
    segment_id: int = Field(description="The segment that says it, or 0 for the title")
    statement: str = Field(min_length=1, description="The statement as the script makes it")
    claim_id: int | None = Field(None, description="The claim it was checked against, or null when none fits")
    status: Literal[ClaimStatus.SUPPORTED, ClaimStatus.UNSUPPORTED, ClaimStatus.CONTRADICTED]
    note: str = Field("", description="What is wrong or missing. Empty when supported.")


class FactReport(BaseModel):
    """Fact-checker to editor. It holds verdicts only, so a checker has no way to change the script."""

    model_config = ConfigDict(extra="forbid")

    script_version: int
    results: list[Result]


class Fix(BaseModel):
    segment_id: int = Field(description="Segment to change, or 0 for the title")
    instruction: str = Field(min_length=1)


class Review(BaseModel):
    """Editor to scriptwriter."""

    model_config = ConfigDict(populate_by_name=True)

    script_version: int
    passed: bool = Field(alias="pass")
    fixes: list[Fix] = Field(max_length=10)


class Revision(BaseModel):
    """Only what changes, so a revision costs a fraction of a script."""

    title: str | None = Field(None, max_length=100, description="Only when a fix names segment 0")
    segments: list[Segment]
    episode: EpisodeNotes | None = Field(None, description="Only when the opening or the ending changed")


class Shot(BaseModel):
    segment_id: int
    on_screen_text: str = Field(max_length=60)
    search_query: str = Field(min_length=1, max_length=80)
    picture: str = Field(max_length=400)


class ShotList(BaseModel):
    shots: list[Shot]


class PostTexts(BaseModel):
    """Metadata writer to the post text. The limits are the platforms' own, or shorter."""

    title: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=4000)
    tags: list[str] = Field(min_length=3, max_length=20)
    tiktok_caption: str = Field(min_length=1, max_length=2200)
    facebook_caption: str = Field(min_length=1, max_length=5000)
    thumbnail_texts: list[str] = Field(min_length=1, max_length=3)


def ids(items: Iterable[Segment]) -> set[int]:
    return {s.id for s in items}
