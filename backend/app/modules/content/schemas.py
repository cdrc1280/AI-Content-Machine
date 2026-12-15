from typing import Self

from pydantic import BaseModel, Field, model_validator


class Scene(BaseModel):
    narration: str = Field(min_length=1, description="What the narrator says in this scene")
    on_screen_text: str = Field(description="At most 5 words shown on screen")
    search_query: str = Field(min_length=1, description="2-4 concrete English words for a stock video search")
    chapter: str = ""
    picture: str = ""  # what an illustrator should draw


class EpisodeNotes(BaseModel):
    """What the next episode needs to know, and proof that this one hooks into its neighbours."""

    picks_up: str = Field("", description="The exact words in the first scene that answer or raise the last hook")
    cliffhanger: str = Field("", description="The exact last sentence of the narration, left unresolved")
    summary: str = Field(min_length=1, description="What happened, in 2-4 sentences")
    open_threads: list[str] = Field(description="Questions still open after this episode")


class Script(BaseModel):
    title: str = Field(min_length=1, description="At most 70 characters")
    thumbnail_text: str = Field(description="2-4 words")
    thumbnail_texts: list[str] = Field(
        default_factory=list, description="Two more thumbnail texts, 2-4 words, each with another idea"
    )
    scenes: list[Scene] = Field(default_factory=list)
    short_scenes: list[Scene] = Field(default_factory=list)
    description: str
    tags: list[str]
    tiktok_caption: str
    facebook_caption: str
    episode: EpisodeNotes | None = None

    @model_validator(mode="after")
    def has_scenes(self) -> Self:
        if not self.scenes and not self.short_scenes:
            raise ValueError("The script has no scenes")
        return self

    @property
    def thumbnail_options(self) -> list[str]:
        return [self.thumbnail_text, *self.thumbnail_texts][:3]
