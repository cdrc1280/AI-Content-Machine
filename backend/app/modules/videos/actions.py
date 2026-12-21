"""Every change the owner can make to a video or batch."""

import shutil
import sqlite3

from app.modules.content.formats import RULES, Format
from app.modules.content.schemas import Script
from app.modules.facts.store import OPEN, add_owner_source, drop_open
from app.modules.looks.store import require_look
from app.modules.production.stock import has_stock_key
from app.modules.publishing.dispatch import active_targets
from app.modules.publishing.schemas import PublicationStatus
from app.modules.publishing.targets import Target
from app.modules.settings.store import load_settings
from app.modules.videos.queries import video_dir
from app.modules.videos.schemas import Hold, Metadata, Mode, NewBatch, VideoStatus
from app.modules.videos.stages import StageName
from app.shared.clock import now_iso
from app.shared.db import connect, transaction
from app.shared.errors import NotFound, RuleViolation

S = VideoStatus


REVIEW_FIRST = 5


def create_batch(new: NewBatch) -> int:
    require_ready_to_make(new.mode, drawn=new.art_style_id is not None)
    with transaction() as conn:
        require_look(conn, new.art_style_id, new.avatar_look_id)
        cursor = conn.execute(
            "INSERT INTO batches (prompt, count, style_id, format, duration, art_style_id, avatar_look_id, mode,"
            " created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                (new.prompt or "").strip() or None, new.count, new.style_id, new.format, new.duration,
                new.art_style_id, new.avatar_look_id, new.mode, now_iso(),
            ),
        )  # fmt: skip
    return int(cursor.lastrowid or 0)


def require_ready_to_make(mode: Mode, drawn: bool = False) -> None:
    if not drawn and not has_stock_key():
        raise RuleViolation("Add PEXELS_API_KEY or PIXABAY_API_KEY to .env first, then run: docker compose up -d")
    if mode is Mode.PUBLISH:
        _require_targets()


def must_review(conn: sqlite3.Connection) -> bool:
    """The first videos of a channel never go out unseen, whatever mode they were made in."""
    if not load_settings().review_first_videos:
        return False
    live = conn.execute("SELECT COUNT(*) FROM videos WHERE status IN ('published', 'partial')").fetchone()[0]
    return int(live) < REVIEW_FIRST


def delete_batch(batch_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM batches WHERE id = ? AND status IN ('queued', 'failed')", (batch_id,))


def cancel_video(video_id: int) -> None:
    with transaction() as conn:
        status = _status(conn, video_id)
        if status in (S.QUEUED, S.SCHEDULED, S.NEEDS_REVIEW):
            # A scheduled video is already rendered: it goes back to review instead of being lost.
            set_status(conn, video_id, S.READY if status is S.SCHEDULED else S.CANCELLED)
        elif status is S.PRODUCING:
            conn.execute("UPDATE videos SET cancel_requested = 1 WHERE id = ?", (video_id,))
        else:
            raise RuleViolation(f"A {status} video cannot be cancelled")


def schedule_video(video_id: int) -> None:
    with transaction() as conn:
        if _status(conn, video_id) is not S.READY:
            raise RuleViolation("Only a video that is ready can be scheduled")
        set_status(conn, video_id, S.SCHEDULED)


def publish_video(video_id: int) -> None:
    with transaction() as conn:
        if _status(conn, video_id) not in (S.READY, S.SCHEDULED):
            raise RuleViolation("Only a video that is ready or scheduled can be published")
        queue_publications(conn, video_id)


def retry_video(video_id: int, include_unverified: bool) -> None:
    """Failed uploads are retried alone; targets that are already live are never posted again."""
    with transaction() as conn:
        status = _status(conn, video_id)
        if status not in (S.FAILED, S.PARTIAL, S.CANCELLED):
            raise RuleViolation(f"A {status} video cannot be retried")
        posts = [
            r["status"] for r in conn.execute("SELECT status FROM publications WHERE video_id = ?", (video_id,))
        ]
        if not posts:
            conn.execute("UPDATE videos SET cancel_requested = 0, hold = NULL WHERE id = ?", (video_id,))
            set_status(conn, video_id, S.QUEUED)
            return
        again = [PublicationStatus.FAILED]
        if include_unverified:
            again.append(PublicationStatus.UNVERIFIED)
        elif PublicationStatus.FAILED not in posts:
            raise RuleViolation("Check on the platform whether this video is live before retrying")
        marks = ",".join("?" * len(again))
        conn.execute(
            f"UPDATE publications SET status = 'pending', error = NULL WHERE video_id = ? AND status IN ({marks})",  # noqa: S608
            [video_id, *again],
        )
        set_status(conn, video_id, S.PUBLISHING)


def add_claim_source(video_id: int, claim_id: int, url: str) -> None:
    """The owner vouches for a claim. When none is left open, the video goes on."""
    with transaction() as conn:
        _require_hold(conn, video_id, Hold.CLAIMS)
        add_owner_source(conn, video_id, claim_id, url)
        left = conn.execute(
            "SELECT 1 FROM claims WHERE video_id = ? AND status IN (?, ?)", (video_id, *OPEN)
        ).fetchone()
        if not left:
            _release(conn, video_id)


def rewrite_video(video_id: int) -> None:
    """Starts the script over, without the claims nobody could support. Research is kept."""
    with transaction() as conn:
        _require_hold(conn, video_id, Hold.CLAIMS, Hold.CRITIC)
        drop_open(conn, video_id)
        conn.execute("DELETE FROM stages WHERE video_id = ? AND name != ?", (video_id, StageName.RESEARCH))
        conn.execute("UPDATE videos SET script = NULL, script_accepted = 0 WHERE id = ?", (video_id,))
        _release(conn, video_id)


def accept_script(video_id: int) -> None:
    """The owner overrules the editor. Facts cannot be overruled here."""
    with transaction() as conn:
        _require_hold(conn, video_id, Hold.CRITIC)
        conn.execute("UPDATE videos SET script_accepted = 1 WHERE id = ?", (video_id,))
        _release(conn, video_id)


def raise_tokens(video_id: int, tokens: int) -> None:
    with transaction() as conn:
        _require_hold(conn, video_id, Hold.TOKENS)
        conn.execute("UPDATE videos SET token_budget = ? WHERE id = ?", (tokens, video_id))
        _release(conn, video_id)


def raise_budget(video_id: int, cap_usd: float) -> None:
    with transaction() as conn:
        _require_hold(conn, video_id, Hold.BUDGET)
        conn.execute("UPDATE videos SET budget_cap_usd = ? WHERE id = ?", (cap_usd, video_id))
        _release(conn, video_id)


def choose_thumbnail(video_id: int, number: int) -> None:
    folder = video_dir(video_id)
    with transaction() as conn:
        _require_editable(conn, video_id)
        option = folder / f"thumbnail-{number}.jpg"
        if not option.exists():
            raise NotFound("This thumbnail does not exist")
        shutil.copyfile(option, folder / "thumbnail.jpg")
        conn.execute("UPDATE videos SET thumbnail = ?, updated_at = ? WHERE id = ?", (number, now_iso(), video_id))


def save_metadata(video_id: int, new: Metadata) -> None:
    with transaction() as conn:
        _require_editable(conn, video_id)
        row = conn.execute("SELECT script FROM videos WHERE id = ?", (video_id,)).fetchone()
        script = Script.model_validate_json(row["script"]).model_copy(update=new.model_dump())
        conn.execute(
            "UPDATE videos SET script = ?, title = ?, updated_at = ? WHERE id = ?",
            (script.model_dump_json(), script.title, now_iso(), video_id),
        )


def delete_video(video_id: int) -> None:
    with transaction() as conn:
        if _status(conn, video_id) in (S.PRODUCING, S.PUBLISHING):
            raise RuleViolation("Wait for this video to finish, or cancel it first")
        conn.execute("DELETE FROM videos WHERE id = ?", (video_id,))
    shutil.rmtree(video_dir(video_id), ignore_errors=True)


def queue_publications(conn: sqlite3.Connection, video_id: int) -> None:
    row = conn.execute("SELECT format FROM videos WHERE id = ?", (video_id,)).fetchone()
    rules = RULES[Format(row["format"])]
    targets = [t for t in _require_targets() if (rules.portrait if t.is_portrait else rules.landscape)]
    if not targets:
        raise RuleViolation("No connected target takes this format. Turn one on in Settings.")
    for target in targets:
        conn.execute(
            "INSERT OR IGNORE INTO publications (video_id, target, updated_at) VALUES (?, ?, ?)",
            (video_id, target, now_iso()),
        )
    set_status(conn, video_id, S.PUBLISHING)


def set_status(conn: sqlite3.Connection, video_id: int, status: VideoStatus, error: str | None = None) -> None:
    conn.execute(
        "UPDATE videos SET status = ?, error = ?, step = NULL, updated_at = ? WHERE id = ?",
        (status, error, now_iso(), video_id),
    )


def _require_hold(conn: sqlite3.Connection, video_id: int, *holds: Hold) -> None:
    _status(conn, video_id)
    row = conn.execute("SELECT status, hold FROM videos WHERE id = ?", (video_id,)).fetchone()
    if row["status"] != S.NEEDS_REVIEW or row["hold"] not in holds:
        raise RuleViolation("This video is not waiting for that decision")


def _release(conn: sqlite3.Connection, video_id: int) -> None:
    conn.execute("UPDATE videos SET hold = NULL, cancel_requested = 0 WHERE id = ?", (video_id,))
    set_status(conn, video_id, S.QUEUED)


def _require_editable(conn: sqlite3.Connection, video_id: int) -> None:
    if _status(conn, video_id) not in (S.READY, S.SCHEDULED):
        raise RuleViolation("Only a rendered video that is not published yet can be changed")


def _require_targets() -> list[Target]:
    targets = active_targets(load_settings().targets)
    if not targets:
        raise RuleViolation("Connect a platform and turn on at least one target first")
    return targets


def _status(conn: sqlite3.Connection, video_id: int) -> VideoStatus:
    row = conn.execute("SELECT status FROM videos WHERE id = ?", (video_id,)).fetchone()
    if row is None:
        raise NotFound("Video not found")
    return VideoStatus(row["status"])
