"""Writes the title and text of a post for one platform, inside that platform's limits."""

from itertools import pairwise

from app.modules.content.schemas import Script
from app.modules.publishing.schemas import PostText
from app.modules.publishing.targets import Target

YOUTUBE_TITLE = 100
YOUTUBE_BODY_BYTES = 4900
YOUTUBE_TAGS = 450
TIKTOK_BODY = 2200
FACEBOOK_TITLE = 250
FACEBOOK_BODY = 5000
SOURCES_SHOWN = 8
# YouTube turns a list into chapters only with three or more entries, the first at 0:00, each 10 s or longer.
MIN_CHAPTERS = 3
MIN_CHAPTER_SECONDS = 10


def post_text(
    target: Target, script: Script, chapters: list[tuple[str, float]], sources: list[str], credits: list[str]
) -> PostText:
    match target.platform:
        case "youtube":
            suffix = " #Shorts" if target is Target.YOUTUBE_SHORTS else ""
            title = _plain(script.title)[: YOUTUBE_TITLE - len(suffix)].rstrip() + suffix
            timeline = chapters if target is Target.YOUTUBE else []
            blocks = [
                _chapter_list(timeline),
                _block("Sources", sources[:SOURCES_SHOWN]),
                _block("Credits", credits),
            ]
            return PostText(title, _join(_plain(script.description), blocks), _fit_tags(script.tags))
        case "tiktok":
            return PostText("", _with_credits(script.tiktok_caption, credits, TIKTOK_BODY), [])
        case _:
            body = _with_credits(script.facebook_caption, credits, FACEBOOK_BODY)
            return PostText(script.title[:FACEBOOK_TITLE], body, [])


def _join(text: str, blocks: list[str]) -> str:
    """Credits are a license condition, so the description gives way before they do."""
    tail = "".join(f"\n\n{b}" for b in blocks if b)
    while len(tail.encode()) > YOUTUBE_BODY_BYTES:
        tail = tail[: tail.rindex("\n")]
    room = YOUTUBE_BODY_BYTES - len(tail.encode())
    return text.encode()[:room].decode(errors="ignore") + tail


def _with_credits(text: str, credits: list[str], limit: int) -> str:
    tail = f"\n\n{_block('Credits', credits)}" if credits else ""
    return (text[: max(0, limit - len(tail))] + tail)[:limit]


def _block(title: str, lines: list[str]) -> str:
    return _plain("\n".join([f"{title}:", *lines])) if lines else ""


def _chapter_list(chapters: list[tuple[str, float]]) -> str:
    gaps = [b[1] - a[1] for a, b in pairwise(chapters)]
    if len(chapters) < MIN_CHAPTERS or chapters[0][1] != 0 or min(gaps) < MIN_CHAPTER_SECONDS:
        return ""
    return "\n".join(f"{_clock(start)} {_plain(title)}" for title, start in chapters)


def _clock(seconds: float) -> str:
    whole = int(seconds)
    hours, minutes = whole // 3600, whole // 60 % 60
    return f"{hours}:{minutes:02}:{whole % 60:02}" if hours else f"{minutes}:{whole % 60:02}"


def _plain(text: str) -> str:
    """YouTube refuses angle brackets."""
    return text.replace("<", "").replace(">", "")


def _fit_tags(tags: list[str]) -> list[str]:
    kept: list[str] = []
    for tag in tags:
        if sum(len(t) + 3 for t in kept) + len(tag) > YOUTUBE_TAGS:
            break
        kept.append(_plain(tag))
    return kept
