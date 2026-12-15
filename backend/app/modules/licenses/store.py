"""No asset without a stored license ends up in a video."""

from app.modules.licenses.schemas import Asset, LicenseForm, MusicFile
from app.shared.clock import now_iso
from app.shared.config import get_config
from app.shared.db import connect, transaction
from app.shared.errors import NotFound, StepFailed

MUSIC_TYPES = {".mp3", ".m4a", ".wav", ".ogg"}


def require_license(asset: Asset) -> Asset:
    if not (asset.license.strip() and asset.source.strip() and asset.rights.strip()):
        raise StepFailed(
            f"No license is stored for {asset.kind} '{asset.key}'. Add it in the Library or remove it."
        )
    return asset


def save_assets(video_id: int, assets: list[Asset]) -> None:
    rows = [
        (video_id, a.kind, a.key, a.source, a.license, a.rights, a.author, a.attribution)
        for a in map(require_license, assets)
    ]
    with transaction() as conn:
        conn.execute("DELETE FROM assets WHERE video_id = ?", (video_id,))
        conn.executemany("INSERT OR IGNORE INTO assets VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)


def video_assets(video_id: int) -> list[Asset]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM assets WHERE video_id = ? ORDER BY kind, key", (video_id,))
        return [Asset(**{k: r[k] for k in Asset.model_fields}) for r in rows]


def credits(video_id: int) -> list[str]:
    """The attribution lines the licenses ask for."""
    return sorted({a.attribution for a in video_assets(video_id) if a.attribution})


def list_music() -> list[MusicFile]:
    with connect() as conn:
        saved = {r["file"]: LicenseForm(**dict(r)) for r in conn.execute("SELECT * FROM music_licenses")}
    return [MusicFile(file=f, license=saved.get(f)) for f in _music_files()]


def save_music_license(file: str, form: LicenseForm) -> None:
    if file not in _music_files():
        raise NotFound("This file is not in the music folder")
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO music_licenses VALUES (?, ?, ?, ?, ?, ?, ?)",
            (file, form.license, form.source, form.rights, form.author, form.attribution, now_iso()),
        )


def _music_files() -> list[str]:
    root = get_config().music_dir
    return sorted(str(f.relative_to(root)) for f in root.rglob("*") if f.suffix.lower() in MUSIC_TYPES)
