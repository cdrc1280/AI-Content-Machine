"""The shapes a video can have. Everything that differs per format is decided here."""

from dataclasses import dataclass
from enum import StrEnum


class Format(StrEnum):
    STANDARD = "standard"
    SHORT = "short"
    LONG = "long"
    FILM = "film"


@dataclass(frozen=True)
class FormatRules:
    durations: tuple[int, ...]
    landscape: bool
    portrait: bool
    chapters: int = 0


RULES: dict[Format, FormatRules] = {
    Format.STANDARD: FormatRules((30, 60, 90), landscape=True, portrait=True),
    Format.SHORT: FormatRules((30, 45, 60), landscape=False, portrait=True),
    Format.LONG: FormatRules((480, 600, 900), landscape=True, portrait=False, chapters=5),
    Format.FILM: FormatRules((1200, 1800, 2400), landscape=True, portrait=False, chapters=10),
}


def check_duration(video_format: Format, duration: int) -> None:
    allowed = RULES[video_format].durations
    if duration not in allowed:
        raise ValueError(f"A {video_format} video can be {', '.join(map(str, allowed))} seconds long")
