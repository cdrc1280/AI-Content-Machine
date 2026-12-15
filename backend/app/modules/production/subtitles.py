"""Subtitle files built from the spoken word times of the final audio."""

from app.modules.production.voice import Word

LANGUAGE_CODES = {"English": "en", "Filipino": "fil", "Taglish": "fil"}
MAX_WORDS = 9
GAP_SECONDS = 0.6


def srt(words: list[Word]) -> str:
    cues = enumerate(_cues(words), 1)
    return "\n".join(f"{n}\n{_time(a, ',')} --> {_time(b, ',')}\n{text}\n" for n, (a, b, text) in cues)


def vtt(words: list[Word]) -> str:
    cues = [f"{_time(a, '.')} --> {_time(b, '.')}\n{_plain(text)}\n" for a, b, text in _cues(words)]
    return "\n".join(["WEBVTT\n", *cues])


def _cues(words: list[Word]) -> list[tuple[float, float, str]]:
    groups: list[list[Word]] = []
    for word in words:
        if groups and len(groups[-1]) < MAX_WORDS and word.start - groups[-1][-1].end < GAP_SECONDS:
            groups[-1].append(word)
        else:
            groups.append([word])
    return [(g[0].start, g[-1].end, " ".join(w.text for w in g)) for g in groups]


def _plain(text: str) -> str:
    """WebVTT reads < and & as markup."""
    return text.replace("&", "&amp;").replace("<", "&lt;")


def _time(seconds: float, mark: str) -> str:
    ms = max(0, round(seconds * 1000))
    return f"{ms // 3_600_000:02}:{ms // 60_000 % 60:02}:{ms // 1000 % 60:02}{mark}{ms % 1000:03}"
