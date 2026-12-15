"""The art styles and genres a video can use."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

HERE = Path(__file__).parent


class Style(BaseModel):
    id: str
    name: str
    description: str
    contrast: float
    saturation: float
    sharpness: float
    brightness: float
    tint: Literal["none", "cold", "warm"]
    tint_strength: float
    letterbox: bool
    vignette: int
    caption_color: tuple[int, int, int]
    keywords: list[str]
    genres: list[str]
    playlist_title: str
    playlist_description: str


class Genre(BaseModel):
    id: str
    name: str
    description: str
    tone: str


@lru_cache
def styles() -> dict[str, Style]:
    return {s["id"]: Style(**s) for s in json.loads((HERE / "styles.json").read_text(encoding="utf-8"))}


@lru_cache
def genres() -> dict[str, Genre]:
    return {g["id"]: Genre(**g) for g in json.loads((HERE / "genres.json").read_text(encoding="utf-8"))}


def known_style(value: str) -> str:
    if value not in styles():
        raise ValueError("Unknown art style")
    return value
