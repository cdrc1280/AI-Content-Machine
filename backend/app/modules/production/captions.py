"""Builds ASS subtitle files: word-by-word captions, scene headlines and thumbnail text."""

from dataclasses import dataclass

from app.modules.production.voice import Word

FONT = "Inter"
Rgb = tuple[int, int, int]


@dataclass(frozen=True)
class Frame:
    width: int
    height: int

    @property
    def portrait(self) -> bool:
        return self.height > self.width


LANDSCAPE = Frame(1920, 1080)
PORTRAIT = Frame(1080, 1920)
HEADLINE_SECONDS = 2.2
LINE_GAP_SECONDS = 0.6


@dataclass(frozen=True)
class Headline:
    text: str
    start: float


def caption_file(words: list[Word], headlines: list[Headline], frame: Frame, color: Rgb) -> str:
    events = [
        _event("Headline", h.start, h.start + HEADLINE_SECONDS, r"{\fad(120,200)}" + _clean(h.text).upper())
        for h in headlines
        if h.text.strip()
    ]
    highlight = r"{\c" + _ass_color(color) + "}"
    for line in _lines(words, 3 if frame.portrait else 6):
        for i, word in enumerate(line):
            end = line[i + 1].start if i + 1 < len(line) else word.end + 0.15
            text = " ".join(
                f"{highlight}{_clean(w.text)}{{\\c&HFFFFFF&}}" if j == i else _clean(w.text)
                for j, w in enumerate(line)
            )
            events.append(_event("Caption", word.start, end, text))
    return _document(frame, events)


def thumbnail_file(text: str, color: tuple[int, int, int]) -> str:
    return _document(LANDSCAPE, [_event("Thumbnail", 0, 10, _clean(text).upper())], color)


def _lines(words: list[Word], size: int) -> list[list[Word]]:
    lines: list[list[Word]] = []
    for word in words:
        if lines and len(lines[-1]) < size and word.start - lines[-1][-1].end < LINE_GAP_SECONDS:
            lines[-1].append(word)
        else:
            lines.append([word])
    return lines


def _clean(text: str) -> str:
    """Braces and backslashes are ASS commands, so they must not come from the script."""
    return " ".join(text.replace("\\", " ").replace("{", "(").replace("}", ")").split())


def _ass_color(rgb: tuple[int, int, int]) -> str:
    r, g, b = rgb
    return f"&H{b:02X}{g:02X}{r:02X}&"


def _time(seconds: float) -> str:
    cs = max(0, round(seconds * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def _event(style: str, start: float, end: float, text: str) -> str:
    return f"Dialogue: 0,{_time(start)},{_time(end)},{style},,0,0,0,,{text}"


def _document(frame: Frame, events: list[str], accent: tuple[int, int, int] = (255, 255, 255)) -> str:
    size = 92 if frame.portrait else 68
    margin = 520 if frame.portrait else 120
    top = 260 if frame.portrait else 110
    white, black, shade = "&H00FFFFFF", "&H00000000", "&H80000000"
    rest = "-1,0,0,0,100,100,0,0,1"
    return "\n".join(
        [
            "[Script Info]",
            "ScriptType: v4.00+",
            f"PlayResX: {frame.width}",
            f"PlayResY: {frame.height}",
            "WrapStyle: 0",
            "ScaledBorderAndShadow: yes",
            "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
            "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding",
            f"Style: Caption,{FONT},{size},{white},{white},{black},{shade},{rest},5,2,2,80,80,{margin},1",
            f"Style: Headline,{FONT},{size},{white},{white},{black},{shade},{rest},5,2,8,80,80,{top},1",
            f"Style: Thumbnail,{FONT},190,&H00{_ass_color(accent)[2:-1]},{white},{black},{shade},{rest}"
            ",12,4,5,90,90,60,1",
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
            *events,
            "",
        ]
    )
