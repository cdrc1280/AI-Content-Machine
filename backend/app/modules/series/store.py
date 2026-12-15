"""Series, their episode plans, and the videos made from them."""

import json
import sqlite3

from app.modules.looks.store import require_look
from app.modules.series.schemas import (
    Bible,
    Episode,
    EpisodePlan,
    MakeEpisodes,
    NewSeries,
    SeriesDetail,
    SeriesSummary,
)
from app.modules.videos.actions import require_ready_to_make
from app.shared.clock import now_iso
from app.shared.db import connect, transaction
from app.shared.errors import NotFound, RuleViolation

# A failed or cancelled video does not count: its episode can be made again.
MADE = (
    "(SELECT v.id FROM videos v WHERE v.episode_id = e.id AND v.status NOT IN ('failed', 'cancelled')"
    " ORDER BY v.id DESC LIMIT 1)"
)


def list_series() -> list[SeriesSummary]:
    with connect() as conn:
        rows = conn.execute(
            f"SELECT s.*, (SELECT COUNT(*) FROM episodes e WHERE e.series_id = s.id AND {MADE} IS NOT NULL)"  # noqa: S608
            " AS made FROM series s ORDER BY s.id DESC"
        ).fetchall()
    return [SeriesSummary(**dict(r)) for r in rows]


def get_series(series_id: int) -> SeriesDetail:
    with connect() as conn:
        row = _row(conn, series_id)
        rows = conn.execute(
            f"SELECT e.*, v.id AS video_id, v.status AS video_status FROM episodes e"  # noqa: S608
            f" LEFT JOIN videos v ON v.id = {MADE} WHERE e.series_id = ? ORDER BY e.number",
            (series_id,),
        ).fetchall()
    episodes = [Episode(**{**dict(r), "hook": r["planned_hook"]}) for r in rows]
    told = [r for r in rows if r["summary"]]
    return SeriesDetail(
        **{k: v for k, v in dict(row).items() if k != "bible"},
        bible=Bible.model_validate_json(row["bible"]) if row["bible"] else None,
        episodes=episodes,
        open_threads=json.loads(told[-1]["threads"]) if told else [],
    )


def add_series(new: NewSeries) -> int:
    with transaction() as conn:
        require_look(conn, new.art_style_id, new.avatar_look_id)
        fields = new.model_dump()
        columns = ", ".join(fields)
        marks = ", ".join("?" * len(fields))
        cursor = conn.execute(
            f"INSERT INTO series ({columns}, created_at) VALUES ({marks}, ?)",  # noqa: S608  names from the schema
            [*fields.values(), now_iso()],
        )
    return int(cursor.lastrowid or 0)


def plan_again(series_id: int) -> None:
    with transaction() as conn:
        if _row(conn, series_id)["status"] != "failed":
            raise RuleViolation("This season is already planned")
        conn.execute("UPDATE series SET status = 'planning', error = NULL WHERE id = ?", (series_id,))


def save_bible(series_id: int, bible: Bible) -> None:
    with transaction() as conn:
        _row(conn, series_id)
        conn.execute("UPDATE series SET bible = ? WHERE id = ?", (bible.model_dump_json(), series_id))


def save_episode(series_id: int, number: int, plan: EpisodePlan) -> None:
    with transaction() as conn:
        count = _row(conn, series_id)["episode_count"]
        if number < count and not plan.hook.strip():
            raise RuleViolation("Every episode before the finale needs a hook")
        if _made(conn, series_id, number):
            raise RuleViolation("This episode already has a video. Delete the video to change its plan.")
        changed = conn.execute(
            "UPDATE episodes SET title = ?, outline = ?, planned_hook = ? WHERE series_id = ? AND number = ?",
            (plan.title, plan.outline, plan.hook.strip(), series_id, number),
        ).rowcount
        if not changed:
            raise NotFound("Episode not found")


def make_episodes(series_id: int, wanted: MakeEpisodes) -> None:
    """Queues the next episodes in order. The worker makes one at a time, so each one knows the last."""
    require_ready_to_make(wanted.mode)
    with transaction() as conn:
        series = _row(conn, series_id)
        if series["status"] != "ready":
            raise RuleViolation("Wait until the season is planned")
        require_look(conn, series["art_style_id"], series["avatar_look_id"])
        episodes = conn.execute(
            f"SELECT e.* FROM episodes e WHERE e.series_id = ? AND {MADE} IS NULL ORDER BY e.number LIMIT ?",  # noqa: S608
            (series_id, wanted.count),
        ).fetchall()
        if not episodes:
            raise RuleViolation("Every episode already has a video")
        for e in episodes:
            conn.execute(
                "INSERT INTO videos (topic, style_id, duration, mode, format, art_style_id, avatar_look_id,"
                " episode_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    f"{series['name']}, episode {e['number']}: {e['title']}", series["style_id"],
                    series["duration"], wanted.mode, series["format"], series["art_style_id"],
                    series["avatar_look_id"], e["id"], now_iso(), now_iso(),
                ),
            )  # fmt: skip


def delete_series(series_id: int) -> None:
    with transaction() as conn:
        _row(conn, series_id)
        busy = conn.execute(
            "SELECT 1 FROM videos v JOIN episodes e ON e.id = v.episode_id WHERE e.series_id = ?"
            " AND v.status IN ('queued', 'producing', 'needs_review')",
            (series_id,),
        ).fetchone()
        if busy:
            raise RuleViolation("Cancel the episodes that are still being made first")
        conn.execute("DELETE FROM series WHERE id = ?", (series_id,))


def _row(conn: sqlite3.Connection, series_id: int) -> sqlite3.Row:
    row: sqlite3.Row | None = conn.execute("SELECT * FROM series WHERE id = ?", (series_id,)).fetchone()
    if row is None:
        raise NotFound("Series not found")
    return row


def _made(conn: sqlite3.Connection, series_id: int, number: int) -> bool:
    row = conn.execute(
        f"SELECT {MADE} FROM episodes e WHERE e.series_id = ? AND e.number = ?",  # noqa: S608
        (series_id, number),
    ).fetchone()
    return row is not None and row[0] is not None
