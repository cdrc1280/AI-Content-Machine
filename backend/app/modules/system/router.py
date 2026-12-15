import shutil
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter
from pydantic import BaseModel

from app.modules.content.catalog import Style, styles
from app.modules.content.formats import RULES, Format
from app.modules.production.stock import trim_cache
from app.shared.clock import now
from app.shared.config import get_config
from app.shared.db import connect

WORKER_SILENT_AFTER = timedelta(seconds=30)

router = APIRouter(prefix="/system", tags=["system"])


class SystemState(BaseModel):
    worker_running: bool
    counts: dict[str, int]
    videos_bytes: int
    cache_bytes: int
    free_bytes: int
    claude_calls_7d: int
    claude_tokens_7d: int


class FormatInfo(BaseModel):
    id: Format
    durations: list[int]
    landscape: bool
    portrait: bool


class Freed(BaseModel):
    bytes: int


@router.get("")
def read_system() -> SystemState:
    config = get_config()
    week_ago = (now() - timedelta(days=7)).isoformat()
    with connect() as conn:
        beat = conn.execute("SELECT at FROM heartbeat").fetchone()
        counts = {
            r["status"]: r["n"] for r in conn.execute("SELECT status, COUNT(*) AS n FROM videos GROUP BY status")
        }
        usage = conn.execute(
            "SELECT COUNT(*) AS calls, COALESCE(SUM(tokens_in + tokens_out), 0) AS tokens"
            " FROM usage_log WHERE provider = 'claude' AND at > ?",
            (week_ago,),
        ).fetchone()
    return SystemState(
        worker_running=beat is not None and now() - datetime.fromisoformat(beat["at"]) < WORKER_SILENT_AFTER,
        counts=counts,
        videos_bytes=_size(config.videos_dir),
        cache_bytes=_size(config.clip_cache_dir),
        free_bytes=shutil.disk_usage(config.data_dir).free,
        claude_calls_7d=usage["calls"],
        claude_tokens_7d=usage["tokens"],
    )


@router.get("/styles")
def read_styles() -> list[Style]:
    return list(styles().values())


@router.get("/formats")
def read_formats() -> list[FormatInfo]:
    return [
        FormatInfo(id=f, durations=list(r.durations), landscape=r.landscape, portrait=r.portrait)
        for f, r in RULES.items()
    ]


@router.post("/clear-cache")
def clear_cache() -> Freed:
    return Freed(bytes=trim_cache(0))


def _size(folder: Path) -> int:
    total = 0
    for file in folder.rglob("*"):
        try:
            if file.is_file():
                total += file.stat().st_size
        except FileNotFoundError:  # the worker deletes temporary files while we count
            continue
    return total
