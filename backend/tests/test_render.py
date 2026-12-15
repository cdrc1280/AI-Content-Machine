import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.modules.content.catalog import styles
from app.modules.content.schemas import Script
from app.modules.licenses.schemas import Asset
from app.modules.looks import store as looks
from app.modules.looks.store import get_art_style
from app.modules.production import captions, pipeline, subtitles
from app.modules.production.music import Track
from app.modules.production.stock import StockClip
from app.modules.production.voice import Word
from app.modules.settings.schemas import AppSettings
from app.shared.errors import Cancelled, StepFailed

FOOTAGE = Asset(kind="footage", key="clip-1", source="https://x.test", license="Test", rights="All")
TUNE = Asset(kind="music", key="a.mp3", source="https://x.test", license="Test", rights="All")


class Quiet:
    def step(self, name: str, progress: int) -> None: ...
    def warn(self, message: str) -> None: ...


def test_script_text_cannot_inject_subtitle_commands() -> None:
    text = captions.caption_file([Word("{\\fs500}boo", 0, 1)], [], captions.PORTRAIT, (255, 0, 0))
    assert "\\fs500" not in text


def test_each_word_is_highlighted_at_its_own_time() -> None:
    words = [Word("three", 0.1, 0.4), Word("hearts", 0.5, 0.9)]
    events = [
        x for x in captions.caption_file(words, [], captions.PORTRAIT, (255, 0, 0)).splitlines() if "Dialogue" in x
    ]
    assert events[0].startswith("Dialogue: 0,0:00:00.10,0:00:00.50")
    assert events[1].startswith("Dialogue: 0,0:00:00.50,0:00:01.05")


@pytest.mark.ffmpeg
@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed")
def test_renders_both_formats_in_sync(tmp_path: Path, script: Script, monkeypatch: pytest.MonkeyPatch) -> None:
    clip = tmp_path / "clip.mp4"
    music = tmp_path / "music.mp3"
    make = ["ffmpeg", "-loglevel", "error", "-f", "lavfi"]
    subprocess.run([*make, "-i", "testsrc=s=640x360:r=25:d=2", str(clip)], check=True)
    subprocess.run([*make, "-i", "sine=220:d=2", str(music)], check=True)

    def speak(_: str, __: str, ___: int, out: Path) -> list[Word]:
        subprocess.run([*make, "-i", "sine=440:d=3.3", str(out)], check=True)
        return [Word("hello", 0.2, 0.8)]

    monkeypatch.setattr(pipeline, "speak", speak)
    monkeypatch.setattr(pipeline, "find_clips", lambda *_: [StockClip(clip, FOOTAGE)])
    monkeypatch.setattr(pipeline, "pick_music", lambda _: Track(music, TUNE))
    out = tmp_path / "out"
    pipeline.render(pipeline.Job(script, styles()["dark_fantasy"], AppSettings(), out, Quiet(), lambda: False))

    for name, size in (("landscape", (1920, 1080)), ("portrait", (1080, 1920))):
        probe = ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out / f"{name}.mp4")]
        streams = json.loads(subprocess.run(probe, capture_output=True, check=True).stdout)["streams"]
        video = next(s for s in streams if s["codec_type"] == "video")
        audio = next(s for s in streams if s["codec_type"] == "audio")
        assert (video["width"], video["height"]) == size
        assert abs(float(video["duration"]) - float(audio["duration"])) < 0.1
        assert 6.9 < float(video["duration"]) < 7.4
    assert (out / "thumbnail.jpg").stat().st_size > 5000
    finals = {"landscape.mp4", "portrait.mp4", "thumbnail.jpg", "landscape.en.srt", "portrait.en.vtt"}
    assert finals <= {p.name for p in out.iterdir()}
    assert (out / "thumbnail-3.jpg").exists()


@pytest.mark.ffmpeg
@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed")
def test_a_stopped_render_goes_on_without_drawing_or_speaking_again(
    tmp_path: Path, script: Script, monkeypatch: pytest.MonkeyPatch
) -> None:
    spoken: list[str] = []
    drawn: list[str] = []

    def speak(text: str, __: str, ___: int, out: Path) -> list[Word]:
        spoken.append(text)
        sine = ["-f", "lavfi", "-i", "sine=440:d=1.5", str(out)]
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *sine], check=True)
        return [Word("hello", 0.2, 0.8)]

    class Pencil:
        def scene(self, scene: object, style: object, size: tuple[int, int], cast: str) -> str:
            drawn.append(cast)
            w, h = size
            ns = "http://www.w3.org/2000/svg"
            size_attributes = f'width="{w}" height="{h}" viewBox="0 0 {w} {h}"'
            return f'<svg xmlns="{ns}" {size_attributes}><rect width="9" height="9"/></svg>'

    monkeypatch.setattr(pipeline, "speak", speak)
    monkeypatch.setattr(looks, "artist", Pencil())
    figure = Pencil().scene(None, None, (800, 900), "")
    drawn.clear()
    art = pipeline.Art(get_art_style(1), "Mara", (figure, figure))
    fail = [True]

    def job() -> pipeline.Job:
        def stop() -> bool:
            return fail[0] and len(drawn) == 3

        return pipeline.Job(script, styles()["dark_fantasy"], AppSettings(), tmp_path / "out", Quiet(), stop, art)

    with pytest.raises(Cancelled):
        pipeline.render(job())
    assert pipeline.drawings_left(job()) == 1
    fail[0] = False
    pipeline.render(job())
    assert (len(spoken), len(drawn)) == (4, 4)
    assert (tmp_path / "out" / "portrait.mp4").exists()


def test_a_drawing_that_cannot_be_rendered_is_drawn_again(
    tmp_path: Path, script: Script, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Pencil:
        def scene(self, *_: object) -> str:
            return "<svg/>"

    class BrokenTool:
        work = tmp_path

        def picture(self, *_: object) -> None:
            raise StepFailed("cannot render")

    monkeypatch.setattr(looks, "artist", Pencil())
    art = pipeline.Art(get_art_style(1), "", None)
    with pytest.raises(StepFailed):
        pipeline._draw(art, BrokenTool(), script.scenes[0], 0, pipeline.PORTRAIT)  # type: ignore[arg-type]
    assert list(tmp_path.glob("drawing-*")) == []


def test_subtitle_times_come_from_the_spoken_words() -> None:
    words = [Word("three", 61.5, 62), Word("<hearts>", 62.1, 62.5), Word("later", 70, 70.4)]
    assert subtitles.srt(words).startswith("1\n00:01:01,500 --> 00:01:02,500\nthree <hearts>\n\n2\n00:01:10,000")
    assert "three &lt;hearts>" in subtitles.vtt(words)
