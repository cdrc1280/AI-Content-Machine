"""All FFmpeg commands. Frames never pass through Python, so memory stays low."""

import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.modules.content.catalog import Style
from app.modules.production.captions import Frame
from app.shared.process import run

FPS = 30
SCENE_PAUSE_SECONDS = 0.25
FFMPEG = ["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error"]
STEP_TIMEOUT = 3 * 3600  # a 40-minute film takes far longer than a short


@dataclass(frozen=True)
class Narrator:
    """Two pictures of the same figure. Switching between them while it speaks looks like talking."""

    closed: str
    talking: str


@dataclass(frozen=True)
class Mix:
    """What goes into the final file. Names are files in the work folder."""

    picture: str
    voice: str
    music: Path | None
    volume: float
    grade: str
    captions: str
    narrator: Narrator | None
    frame: Frame


@dataclass(frozen=True)
class Ffmpeg:
    """Runs commands inside one video's work folder."""

    work: Path
    should_stop: Callable[[], bool]

    def _run(self, *args: str) -> None:
        run([*FFMPEG, *args], cwd=self.work, timeout=STEP_TIMEOUT, should_stop=self.should_stop)

    def duration(self, file: str) -> float:
        cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", file]
        return float(run(cmd, cwd=self.work, timeout=30).strip())

    def pad_voice(self, mp3: str, wav: str) -> None:
        self._run("-i", mp3, "-af", f"apad=pad_dur={SCENE_PAUSE_SECONDS}", "-ar", "48000", "-ac", "1", wav)

    def concat(self, files: list[str], out: str) -> None:
        listing = self.work / f"{out}.txt"
        listing.write_text("".join(f"file '{f}'\n" for f in files))
        self._run("-f", "concat", "-safe", "0", "-i", listing.name, "-c", "copy", out)

    def segment(self, clip: Path | None, frames: int, frame: Frame, out: str, zoom_in: bool) -> None:
        """One shot: cropped to fill the frame, with a slow zoom. No clip gives a plain dark backdrop."""
        w, h = frame.width, frame.height
        seconds = frames / FPS
        if clip is None:
            source = ["-f", "lavfi", "-i", f"color=c=0x14171c:s={w}x{h}:r={FPS}"]
            video_filter = "format=yuv420p"
        else:
            still = clip.suffix == ".png"
            source = [
                *(["-loop", "1", "-framerate", str(FPS)] if still else ["-stream_loop", "-1"]),
                "-i",
                str(clip),
            ]
            travel = f"min(t/{seconds:.3f},1)"
            zoom = f"1+0.06*{travel}" if zoom_in else f"1.06-0.06*{travel}"
            video_filter = (
                f"fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
                f"scale=w='2*trunc({w}*({zoom})/2)':h='2*trunc({h}*({zoom})/2)':eval=frame,"
                f"crop={w}:{h},setsar=1,format=yuv420p"
            )
        self._run(
            *source, "-frames:v", str(frames), "-vf", video_filter, "-an",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", out,
        )  # fmt: skip

    def picture(self, svg: str, width: int, height: int, out: str) -> None:
        self._run("-i", svg, "-frames:v", "1", "-vf", f"scale={width}:{height}", out)

    def finish(self, mix: Mix, out: str) -> None:
        """Grades the picture, adds the narrator, burns captions, ducks music and writes the final MP4."""
        inputs = ["-i", mix.picture, "-i", mix.voice]
        loudness = "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"
        if mix.music:
            inputs += ["-stream_loop", "-1", "-i", str(mix.music)]
            audio = (
                f"[1:a]asplit[v1][v2];[2:a]aresample=48000,volume={mix.volume}[m];"
                "[m][v1]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck];"
                f"[v2][duck]amix=inputs=2:duration=first:normalize=0,{loudness}[a]"
            )
        else:
            audio = f"[1:a]{loudness}[a]"
        video = f"[0:v]{mix.grade}[graded]"
        last = "graded"
        if mix.narrator:
            first = 3 if mix.music else 2
            inputs += ["-i", mix.narrator.closed, "-i", mix.narrator.talking]
            height, bottom = (340, 170) if mix.frame.portrait else (360, 0)
            place = f"x=40:y=H-h-{bottom}"
            video += (
                f";[{first}:v]scale=-2:{height}[closed];[{first + 1}:v]scale=-2:{height}[talking]"
                f";[graded][closed]overlay={place}[n1]"
                f";[n1][talking]overlay={place}:enable='lt(mod(t,0.26),0.13)'[n2]"
            )
            last = "n2"
        video += f";[{last}]ass={mix.captions},format=yuv420p[v]"
        self._run(
            *inputs, "-filter_complex", f"{video};{audio}",
            "-map", "[v]", "-map", "[a]", "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-maxrate", "10M", "-bufsize", "20M", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out,
        )  # fmt: skip

    def thumbnail(self, video: str, grade: str, captions: str, out: str) -> None:
        fill = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080"
        self._run(
            "-ss", "0.5", "-i", video, "-frames:v", "1",
            "-vf", f"{fill},{grade},eq=brightness=-0.08,ass={captions},scale=1280:720",
            "-q:v", "3", out,
        )  # fmt: skip


def look(style: Style, portrait: bool) -> str:
    """The art style as a filter chain. Vertical video never gets black bars."""
    shift = {"none": 0.0, "cold": -1.0, "warm": 1.0}[style.tint] * style.tint_strength * 0.5
    red, green, blue = style.brightness * (1 + shift), style.brightness, style.brightness * (1 - shift)
    chain = [
        f"colorchannelmixer=rr={red:.3f}:gg={green:.3f}:bb={blue:.3f}",
        f"eq=contrast={style.contrast}:saturation={style.saturation}",
    ]
    if style.sharpness > 1:
        chain.append(f"unsharp=5:5:{min(style.sharpness - 1, 1):.2f}")
    if style.vignette:
        chain.append(f"vignette=angle={style.vignette / 160 * math.pi / 5:.3f}")
    chain.append("noise=alls=5:allf=t")
    if style.letterbox and not portrait:
        chain.append("drawbox=y=0:h=ih*0.08:t=fill:c=black,drawbox=y=ih*0.92:h=ih*0.08:t=fill:c=black")
    return ",".join(chain)
