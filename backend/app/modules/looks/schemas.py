import re
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.modules.settings.schemas import Voice

# Asking for someone's signature look is refused here; Claude is told the same when it draws.
SIGNATURE_LOOK = re.compile(
    r"\b(in the style of|inspired by|à la|a la|ghibli|miyazaki|disney|pixar|dreamworks|marvel|dc comics|pokemon|"
    r"pokémon|simpsons|south park|rick and morty|nintendo|hello kitty|sanrio|banksy|kurzgesagt|tim burton|"
    r"studio trigger|toei|shinkai|takashi murakami|kaws)\b",
    re.IGNORECASE,
)


def _own_look(value: str) -> str:
    found = SIGNATURE_LOOK.search(value)
    if found:
        raise ValueError(f"Describe traits such as shapes, light and texture instead of '{found.group()}'")
    return value


Trait = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300), AfterValidator(_own_look)
]
Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


class ArtStyleForm(BaseModel):
    name: Trait
    technique: Trait
    palette: list[Color] = Field(min_length=3, max_length=8)
    line_weight: Trait
    lighting: Trait
    framing: Trait
    background: Trait


class DrawingStatus(StrEnum):
    QUEUED = "queued"
    DONE = "done"
    FAILED = "failed"


class Drawing(BaseModel):
    id: int
    art_style_id: int
    avatar_id: int | None
    status: DrawingStatus
    error: str | None
    updated_at: str


class ArtStyle(ArtStyleForm):
    id: int
    preview: Drawing | None


class AvatarForm(BaseModel):
    """An invented, stylized character. Its voice and pace replace the ones in Settings."""

    name: Trait
    appearance: Trait
    hair: Trait
    outfit: Trait
    age_range: Literal["young adult", "adult", "middle-aged", "older adult"]
    background: Trait
    voice: Voice
    language: Literal["English", "Filipino", "Taglish"]
    pace: int = Field(0, ge=-30, le=30, description="Percent faster or slower than normal speech")
    invented: Literal[True] = Field(description="The owner confirms this is not a real person")


class Avatar(AvatarForm):
    id: int
    looks: list[Drawing]


class LookRequest(BaseModel):
    art_style_id: int
