"""Turns a script into the finished files. Each step keeps its result, so a retry goes on from there."""

import hashlib
import math
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from app.modules.content.catalog import Style
from app.modules.content.schemas import Scene, Script
from app.modules.licenses.schemas import Asset
from app.modules.looks import store as looks
from app.modules.looks.artist import AVATAR_SIZE
from app.modules.looks.schemas import ArtStyleForm
from app.modules.production import captions, subtitles
from app.modules.production.captions import LANDSCAPE, PORTRAIT, Frame, Headline, Rgb
from app.modules.production.ffmpeg import FPS, Ffmpeg, Mix, Narrator, look
from app.modules.production.music import pick_music, unlicensed_count
from app.modules.production.stock import find_clips, trim_cache
from app.modules.production.voice import Word, speak
from app.modules.settings.schemas import AppSettings
from app.shared.errors import Cancelled, StepFailed

SHOT_SECONDS = 5.0
WORK = "work"
MARK = "made-from.txt"
TITLE_SECONDS_FROM = 480  # videos this long open with a title card
FONT = Asset(
    kind="font",
    key="Inter",
    source="https://rsms.me/inter/",
    license="SIL Open Font License 1.1",
    rights="Free for commercial use, also in videos. No credit required.",
    author="The Inter Project Authors",
)


class Reporter(Protocol):
    def step(self, name: str, progress: int) -> None: ...
    def warn(self, message: str) -> None: ...


@dataclass(frozen=True)
class Art:
    """Set when the scenes are drawn instead of using footage."""

    style: ArtStyleForm
    cast: str = ""
    narrator: tuple[str, str] | None = None  # SVG with the mouth closed, and open


@dataclass(frozen=True)
class Job:
    script: Script
    style: Style
    settings: AppSettings
    out_dir: Path
    report: Reporter
    should_stop: Callable[[], bool]
    art: Art | None = None
    voice: str = ""  # empty means the voice from Settings
    pace: int = 0


class Rendered(BaseModel):
    chapters: list[tuple[str, float]] = []
    assets: list[Asset] = []


class SpokenScene(BaseModel):
    words: list[tuple[str, float, float]]
    seconds: float


class CutScene(BaseModel):
    shots: list[str]
    assets: list[Asset]


def render(job: Job) -> Rendered:
    work = _work_folder(job)
    done = Rendered(assets=[FONT])
    script = job.script
    tracks = [(LANDSCAPE, script.scenes), (PORTRAIT, script.short_scenes)]
    tracks = [(frame, scenes) for frame, scenes in tracks if scenes]
    share = 80 // len(tracks)
    for n, (frame, scenes) in enumerate(tracks):
        _render_track(job, work, scenes, frame, done, 15 + n * share, share)
    job.report.step("Making thumbnails", 95)
    _thumbnails(job, work / _name(tracks[0][0]), tracks[0][1])
    trim_cache()
    return done


def drawings_left(job: Job) -> int:
    """Pictures a render still has to make. Old ones do not count when the render will start over."""
    if not job.art:
        return 0
    work = job.out_dir / WORK
    tracks = (("landscape", job.script.scenes), ("portrait", job.script.short_scenes))
    usable = _is_current(work, _fingerprint(job))
    return sum(
        not (usable and (work / name / f"drawing-{i}.svg").exists())
        for name, scenes in tracks
        for i in range(len(scenes))
    )


def _fingerprint(job: Job) -> str:
    settings = job.settings.model_dump_json(include={"voice", "music_volume", "language", "burn_captions"})
    art = repr(job.art)
    made_from = f"{job.script.model_dump_json()}{settings}{job.style!r}{art}{job.voice}{job.pace}"
    return hashlib.sha256(made_from.encode()).hexdigest()


def _is_current(work: Path, fingerprint: str) -> bool:
    mark = work / MARK
    return mark.exists() and mark.read_text() == fingerprint


def _work_folder(job: Job) -> Path:
    """Results are reused only while everything they were made from is unchanged."""
    fingerprint = _fingerprint(job)
    work = job.out_dir / WORK
    if not _is_current(work, fingerprint):
        shutil.rmtree(job.out_dir, ignore_errors=True)
        work.mkdir(parents=True)
        _save(work / MARK, fingerprint)
    return work


def _render_track(
    job: Job, root: Path, scenes: list[Scene], frame: Frame, done: Rendered, base: int, share: int
) -> None:
    label = _name(frame)
    work = root / label
    work.mkdir(exist_ok=True)
    tool = Ffmpeg(work, job.should_stop)

    job.report.step(f"Recording voice ({label})", base)
    words: list[Word] = []
    starts = [0.0]
    for i, scene in enumerate(scenes):
        _check(job)
        spoken = _speak(job, tool, scene, i)
        words += [Word(text, a + starts[-1], b + starts[-1]) for text, a, b in spoken.words]
        starts.append(starts[-1] + spoken.seconds)
    done.chapters += [(s.chapter, starts[i]) for i, s in enumerate(scenes) if s.chapter]

    shots: list[str] = []
    used: set[str] = {a.key for a in done.assets}
    for i, scene in enumerate(scenes):
        _check(job)
        verb = "Drawing" if job.art else "Finding and cutting clips"
        job.report.step(f"{verb} ({label} {i + 1}/{len(scenes)})", base + 5 + (share - 20) * i // len(scenes))
        # Whole-frame boundaries from the running total, so picture and voice never drift apart.
        frames = round(starts[i + 1] * FPS) - round(starts[i] * FPS)
        cut = _cut(job, tool, scene, i, frames, frame, used)
        shots += cut.shots
        done.assets += cut.assets
        used.update(a.key for a in cut.assets)  # a resumed scene must count too

    _subtitle_files(job, words, label)
    out = job.out_dir / f"{label}.mp4"
    if out.exists():
        _keep_music(work, done)
        return
    _check(job)
    job.report.step(f"Rendering {label} video", base + share - 13)
    tool.concat([f"voice-{i}.wav" for i in range(len(scenes))], "voice.wav")
    tool.concat(shots, "picture.mp4")
    music = pick_music(job.style.id)
    if music:
        done.assets.append(music.asset)
        _save(work / "music.json", music.asset.model_dump_json())
    elif unlicensed_count():
        job.report.warn("No music: the tracks in the music folder have no license saved. Add it in the Library.")
    headlines = [Headline(s.on_screen_text, starts[i]) for i, s in enumerate(scenes)]
    if starts[-1] >= TITLE_SECONDS_FROM:
        headlines[0] = Headline(job.script.title, 0)
    spoken_words = words if job.settings.burn_captions else []
    text = captions.caption_file(spoken_words, headlines, frame, _accent(job))
    (work / "captions.ass").write_text(text, encoding="utf-8")
    mix = Mix(
        picture="picture.mp4",
        voice="voice.wav",
        music=music.path if music else None,
        volume=job.settings.music_volume,
        grade=_grade(job, frame.portrait),
        captions="captions.ass",
        narrator=_narrator(job, tool),
        frame=frame,
    )
    tool.finish(mix, "final.mp4")
    (work / "final.mp4").replace(out)


def _speak(job: Job, tool: Ffmpeg, scene: Scene, i: int) -> SpokenScene:
    saved = tool.work / f"voice-{i}.json"
    if saved.exists():
        return SpokenScene.model_validate_json(saved.read_text())
    words = speak(scene.narration, job.voice or job.settings.voice, job.pace, tool.work / f"voice-{i}.mp3")
    tool.pad_voice(f"voice-{i}.mp3", f"voice-{i}.wav")
    spoken = SpokenScene(words=[(w.text, w.start, w.end) for w in words], seconds=tool.duration(f"voice-{i}.wav"))
    _save(saved, spoken.model_dump_json())
    return spoken


def _cut(job: Job, tool: Ffmpeg, scene: Scene, i: int, total: int, frame: Frame, used: set[str]) -> CutScene:
    saved = tool.work / f"scene-{i}.json"
    if saved.exists():
        return CutScene.model_validate_json(saved.read_text())
    wanted = max(1, math.ceil(total / FPS / SHOT_SECONDS))
    assets: list[Asset] = []
    clips: list[Path | None]
    if job.art:
        clips = [_draw(job.art, tool, scene, i, frame)] * wanted
    else:
        queries = [scene.search_query, f"{job.style.keywords[0]} {scene.search_query}", *job.style.keywords]
        found = find_clips(queries, wanted, frame.portrait, used)
        clips = [c.path for c in found]
        assets = [c.asset for c in found]
        if not clips:
            job.report.warn(f"No stock clip for '{scene.search_query}'; used a plain background")
            clips = [None]
    shots = []
    for n, clip in enumerate(clips):
        frames = total * (n + 1) // len(clips) - total * n // len(clips)
        shots.append(f"shot-{i}-{n}.mp4")
        tool.segment(clip, frames, frame, shots[-1], zoom_in=(i + n) % 2 == 0)
    cut = CutScene(shots=shots, assets=assets)
    _save(saved, cut.model_dump_json())
    return cut


def _draw(art: Art, tool: Ffmpeg, scene: Scene, i: int, frame: Frame) -> Path:
    svg = tool.work / f"drawing-{i}.svg"
    if not svg.exists():
        size = (frame.width, frame.height)
        _save(svg, looks.artist.scene(scene, art.style, size, art.cast))
    try:
        tool.picture(svg.name, frame.width, frame.height, f"drawing-{i}.png")
    except StepFailed:
        svg.unlink()  # a retry must draw it again, not fail on the same file
        raise
    return tool.work / f"drawing-{i}.png"


def _narrator(job: Job, tool: Ffmpeg) -> Narrator | None:
    if not job.art or not job.art.narrator:
        return None
    for name, svg in zip(("closed", "talking"), job.art.narrator, strict=True):
        (tool.work / f"{name}.svg").write_text(svg, encoding="utf-8")
        tool.picture(f"{name}.svg", *AVATAR_SIZE, f"{name}.png")
    return Narrator("closed.png", "talking.png")


def _subtitle_files(job: Job, words: list[Word], label: str) -> None:
    code = subtitles.LANGUAGE_CODES[job.settings.language]
    (job.out_dir / f"{label}.{code}.srt").write_text(subtitles.srt(words), encoding="utf-8")
    (job.out_dir / f"{label}.{code}.vtt").write_text(subtitles.vtt(words), encoding="utf-8")


def _thumbnails(job: Job, work: Path, scenes: list[Scene]) -> None:
    """Three options: another moment and, when the script has them, another text. The first is the default."""
    texts = job.script.thumbnail_options
    moments = [0, len(scenes) // 2, len(scenes) - 1]
    tool = Ffmpeg(work, job.should_stop)
    for n, moment in enumerate(moments, 1):
        text = captions.thumbnail_file(texts[(n - 1) % len(texts)], _accent(job))
        (work / "thumb.ass").write_text(text, encoding="utf-8")
        tool.thumbnail(f"shot-{moment}-0.mp4", _grade(job, portrait=False), "thumb.ass", f"thumbnail-{n}.jpg")
        (work / f"thumbnail-{n}.jpg").replace(job.out_dir / f"thumbnail-{n}.jpg")
    shutil.copyfile(job.out_dir / "thumbnail-1.jpg", job.out_dir / "thumbnail.jpg")


def _grade(job: Job, portrait: bool) -> str:
    """Drawings already have their palette, so the footage look would only distort them."""
    return "null" if job.art else look(job.style, portrait)


def _accent(job: Job) -> Rgb:
    if not job.art:
        return job.style.caption_color
    # The most saturated colour of the palette stands out from white text.
    colors = [(int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)) for c in job.art.style.palette]
    return max(colors, key=lambda c: max(c) - min(c))


def _keep_music(work: Path, done: Rendered) -> None:
    saved = work / "music.json"
    if saved.exists():
        done.assets.append(Asset.model_validate_json(saved.read_text()))


def _save(path: Path, text: str) -> None:
    """All or nothing, so a power cut never leaves half a file for the next try."""
    part = path.with_name(f"{path.name}.part")
    part.write_text(text, encoding="utf-8")
    part.replace(path)


def _name(frame: Frame) -> str:
    return "portrait" if frame.portrait else "landscape"


def _check(job: Job) -> None:
    if job.should_stop():
        raise Cancelled
