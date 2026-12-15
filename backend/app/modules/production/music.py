"""Music the owner drops into music/ or music/<style id>/. Only tracks with a stored license are used."""

import random
from dataclasses import dataclass
from pathlib import Path

from app.modules.licenses.schemas import Asset
from app.modules.licenses.store import list_music
from app.shared.config import get_config


@dataclass(frozen=True)
class Track:
    path: Path
    asset: Asset


def pick_music(style_id: str) -> Track | None:
    licensed = [m for m in list_music() if m.license]
    for folder in (style_id, "."):
        tracks = [m for m in licensed if str(Path(m.file).parent) == folder]
        if tracks:
            choice = random.choice(tracks)
            assert choice.license  # noqa: S101  filtered above
            asset = Asset(kind="music", key=choice.file, **choice.license.model_dump())
            return Track(get_config().music_dir / choice.file, asset)
    return None


def unlicensed_count() -> int:
    return sum(m.license is None for m in list_music())
