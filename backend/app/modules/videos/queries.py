import json
import sqlite3
from pathlib import Path
from typing import Literal

from app.modules.agents.handoffs import Draft, Review
from app.modules.content.schemas import Script
from app.modules.costs.budget import estimate, token_budget, tokens_used
from app.modules.costs.ledger import spent
from app.modules.facts.store import claims, sources
from app.modules.licenses.store import video_assets
from app.modules.settings.store import load_settings
from app.modules.videos.schemas import (
    AiUse,
    BatchState,
    Cost,
    EpisodeOf,
    Event,
    Hold,
    Publication,
    VideoDetail,
    VideoPage,
    VideoStatus,
    VideoSummary,
)
from app.modules.videos.stages import StageName, list_stages, saved
from app.shared.config import get_config
from app.shared.db import connect
from app.shared.errors import NotFound

FileKind = Literal["landscape", "portrait", "thumbnail", "thumbnail-1", "thumbnail-2", "thumbnail-3"]
FILES: dict[FileKind, str] = {
    "landscape": "landscape.mp4",
    "portrait": "portrait.mp4",
    "thumbnail": "thumbnail.jpg",
    "thumbnail-1": "thumbnail-1.jpg",
    "thumbnail-2": "thumbnail-2.jpg",
    "thumbnail-3": "thumbnail-3.jpg",
}


def video_dir(video_id: int) -> Path:
    return get_config().videos_dir / str(video_id)


def video_file(video_id: int, kind: FileKind) -> Path:
    path = video_dir(video_id) / FILES[kind]
    if not path.exists():
        raise NotFound("This file has been deleted or was never rendered")
    return path


def subtitle_files(video_id: int) -> list[str]:
    """Names such as landscape.en.srt."""
    return sorted(f.name for kind in ("srt", "vtt") for f in video_dir(video_id).glob(f"*.{kind}"))


def subtitle_file(video_id: int, name: str) -> Path:
    if name not in subtitle_files(video_id):
        raise NotFound("This subtitle file does not exist")
    return video_dir(video_id) / name


def list_videos(status: VideoStatus | None, limit: int, offset: int) -> VideoPage:
    where, args = ("WHERE status = ?", [status]) if status else ("", [])
    with connect() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM videos {where}", args).fetchone()[0]  # noqa: S608
        rows = conn.execute(
            f"SELECT * FROM videos {where} ORDER BY id DESC LIMIT ? OFFSET ?",  # noqa: S608
            [*args, limit, offset],
        ).fetchall()
        posts = _publications(conn, [r["id"] for r in rows])
        batches = conn.execute(
            "SELECT id, prompt, count, status, error FROM batches"
            " WHERE status IN ('queued', 'failed') ORDER BY id DESC"
        ).fetchall()
    return VideoPage(
        videos=[VideoSummary(**dict(r), publications=posts.get(r["id"], [])) for r in rows],
        total=total,
        pending_batches=[BatchState(**dict(b)) for b in batches],
    )


def get_video(video_id: int) -> VideoDetail:
    with connect() as conn:
        row = conn.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
        if row is None:
            raise NotFound("Video not found")
        events = conn.execute(
            "SELECT level, message, at FROM events WHERE video_id = ? ORDER BY id DESC LIMIT 100", (video_id,)
        ).fetchall()
        posts = _publications(conn, [video_id])
        episode = conn.execute(
            "SELECT s.id AS series_id, s.name AS series, e.number FROM episodes e"
            " JOIN series s ON s.id = e.series_id WHERE e.id = ?",
            (row["episode_id"],),
        ).fetchone()
    data = dict(row)
    data["script"] = Script.model_validate_json(data["script"]) if data["script"] else None
    data["ai_use"] = AiUse.model_validate_json(data["ai_use"]) if data["ai_use"] else None
    data["chapters"] = json.loads(data["chapters"] or "[]")
    drawings = scene_count(data["script"]) if data["script"] and row["art_style_id"] else 0
    cost = Cost(
        spent_usd=round(spent(video_id), 2),
        estimate_usd=None if row["has_files"] or not row["script"] else estimate(video_id, drawings),
        cap_usd=row["budget_cap_usd"] or load_settings().budget_cap_usd,
        tokens=tokens_used(video_id),
        token_budget=token_budget(video_id),
    )
    review, draft = saved(video_id, StageName.EDIT, Review), saved(video_id, StageName.SCRIPT, Draft)
    return VideoDetail(
        **data,
        publications=posts.get(video_id, []),
        events=[Event(**dict(e)) for e in events],
        episode_of=EpisodeOf(**dict(episode)) if episode else None,
        sources=sources(video_id),
        claims=claims(video_id),
        assets=video_assets(video_id),
        cost=cost,
        stages=list_stages(video_id),
        editor_notes=[f.instruction for f in review.fixes] if review and row["hold"] == Hold.CRITIC else [],
        draft=[s.text for s in draft.segments] if draft and data["script"] is None else [],
        thumbnails=sum((video_dir(video_id) / f"thumbnail-{n}.jpg").exists() for n in (1, 2, 3)),
        subtitles=subtitle_files(video_id),
    )


def scene_count(script: Script) -> int:
    return len(script.scenes) + len(script.short_scenes)


def recent_titles(limit: int = 40, before: int | None = None) -> list[str]:
    """Titles of earlier videos. Those that failed or were cancelled told nobody anything, so they do not count."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT COALESCE(title, topic) AS t FROM videos WHERE status NOT IN ('failed', 'cancelled')"
            " AND (? IS NULL OR id < ?) ORDER BY id DESC LIMIT ?",
            (before, before, limit),
        )
        return [r["t"] for r in rows]


def last_scripts(before: int, limit: int = 10) -> list[dict[str, str]]:
    """How earlier videos opened and ended: enough to see a pattern, far cheaper than whole scripts."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT title, script FROM videos WHERE script IS NOT NULL AND id != ? AND status NOT IN"
            " ('failed', 'cancelled') ORDER BY id DESC LIMIT ?",
            (before, limit),
        ).fetchall()
    found = []
    for row in rows:
        script = Script.model_validate_json(row["script"])
        scenes = script.scenes or script.short_scenes
        found.append({"title": row["title"], "opening": scenes[0].narration, "ending": scenes[-1].narration})
    return found


def _publications(conn: sqlite3.Connection, ids: list[int]) -> dict[int, list[Publication]]:
    marks = ",".join("?" * len(ids))
    rows = conn.execute(f"SELECT * FROM publications WHERE video_id IN ({marks}) ORDER BY id", ids)  # noqa: S608
    grouped: dict[int, list[Publication]] = {}
    for r in rows:
        item = Publication(**{k: r[k] for k in Publication.model_fields})
        grouped.setdefault(r["video_id"], []).append(item)
    return grouped
