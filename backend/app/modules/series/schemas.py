from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator

from app.modules.content.catalog import known_style
from app.modules.content.formats import Format, check_duration
from app.modules.videos.schemas import Mode, VideoStatus

Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Long = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]


class NewSeries(BaseModel):
    name: Line
    premise: Long
    fiction: bool = False
    episode_count: int = Field(10, ge=2, le=30)
    style_id: Annotated[str, AfterValidator(known_style)]
    art_style_id: int | None = None
    avatar_look_id: int | None = None
    format: Format = Format.STANDARD
    duration: int = 60

    @model_validator(mode="after")
    def fits_format(self) -> Self:
        check_duration(self.format, self.duration)
        return self


class Bible(BaseModel):
    narrator: Long = Field(description="Who tells it and how they sound")
    characters: list[str] = Field(description="Recurring characters: name, role and fixed looks. Empty if none.")
    arc: Long = Field(description="How the season moves from the first episode to the finale")


class EpisodePlan(BaseModel):
    title: Line
    outline: Long = Field(description="What happens, in 2-5 sentences")
    hook: str = Field("", max_length=500, description="The question this episode ends on. Empty for the finale.")


class SeasonPlan(BaseModel):
    bible: Bible
    episodes: list[EpisodePlan]


class Episode(EpisodePlan):
    number: int
    summary: str | None
    video_id: int | None
    video_status: VideoStatus | None


class SeriesSummary(BaseModel):
    id: int
    name: str
    premise: str
    status: Literal["planning", "ready", "failed"]
    error: str | None
    episode_count: int
    made: int


class SeriesDetail(NewSeries):
    id: int
    status: Literal["planning", "ready", "failed"]
    error: str | None
    bible: Bible | None
    episodes: list[Episode]
    open_threads: list[str]


class MakeEpisodes(BaseModel):
    count: int = Field(1, ge=1, le=30)
    mode: Mode = Mode.REVIEW
