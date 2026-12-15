"""Background process with four threads: rendering, publishing, planning and drawing, Telegram messages."""

import fcntl
import json
import logging
import shutil
import signal
import sqlite3
import threading
from collections.abc import Callable

from app.modules.agents.scout import pick_topics
from app.modules.channel.stats import collect_due_stats
from app.modules.content.catalog import styles
from app.modules.content.schemas import Script
from app.modules.facts.store import used_sources
from app.modules.licenses.store import credits
from app.modules.looks.store import draw_next
from app.modules.notifications.schemas import NoticeKind
from app.modules.notifications.store import deliver_next, notify
from app.modules.notifications.telegram import TelegramBusy
from app.modules.publishing.dispatch import publish
from app.modules.publishing.schemas import Post, PostText, PublicationStatus, PublishUncertain
from app.modules.publishing.targets import Target
from app.modules.publishing.text import post_text
from app.modules.schedule.slots import run_due_slot
from app.modules.series.planner import plan_next
from app.modules.settings.store import load_settings
from app.modules.videos.actions import REVIEW_FIRST, must_review, queue_publications, set_status
from app.modules.videos.production import produce
from app.modules.videos.queries import recent_titles, video_dir
from app.modules.videos.retention import delete_old_work
from app.modules.videos.schemas import Mode, VideoStatus
from app.modules.videos.stages import NeedsDecision, recover_stages
from app.shared.clock import now_iso
from app.shared.config import get_config
from app.shared.db import connect, migrate, transaction
from app.shared.errors import Cancelled, RuleViolation, StepFailed

log = logging.getLogger("worker")
stopping = threading.Event()
IDLE_SECONDS = 2
TELEGRAM_RETRY_SECONDS = 30
P = PublicationStatus


def recover() -> None:
    """After a crash: renders start again, but a half-done upload waits for the owner to check it."""
    with transaction() as conn:
        conn.execute("UPDATE videos SET status = 'queued', step = NULL, progress = 0 WHERE status = 'producing'")
        conn.execute(
            "UPDATE publications SET status = ?, error = 'The app stopped during this upload' WHERE status = ?",
            (P.UNVERIFIED, P.UPLOADING),
        )
    recover_stages()


def expand_batch() -> bool:
    with connect() as conn:
        batch = conn.execute("SELECT * FROM batches WHERE status = 'queued' ORDER BY id LIMIT 1").fetchone()
    if batch is None:
        return False
    earlier = recent_titles(500)
    try:
        picks = pick_topics(batch["prompt"], batch["count"], styles()[batch["style_id"]], earlier)
    except StepFailed as e:
        with transaction() as conn:
            conn.execute("UPDATE batches SET status = 'failed', error = ? WHERE id = ?", (str(e), batch["id"]))
            notify(conn, NoticeKind.FAILED, "Topics could not be written", str(e))
        return True
    with transaction() as conn:
        # The owner may have deleted the batch while Claude was writing.
        if not conn.execute("UPDATE batches SET status = 'expanded' WHERE id = ?", (batch["id"],)).rowcount:
            return True
        conn.executemany(
            "INSERT INTO videos (batch_id, topic, angle, style_id, format, duration, art_style_id, avatar_look_id,"
            " mode, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    batch["id"], p.topic, p.angle, batch["style_id"], batch["format"], batch["duration"],
                    batch["art_style_id"], batch["avatar_look_id"], batch["mode"], now_iso(), now_iso(),
                )
                for p in picks
            ],
        )  # fmt: skip
    return True


class Progress:
    def __init__(self, video_id: int) -> None:
        self.video_id = video_id

    def step(self, name: str, progress: int) -> None:
        with connect() as conn:
            conn.execute(
                "UPDATE videos SET step = ?, progress = ?, updated_at = ? WHERE id = ?",
                (name, progress, now_iso(), self.video_id),
            )
            _event(conn, self.video_id, "info", name)

    def warn(self, message: str) -> None:
        with connect() as conn:
            _event(conn, self.video_id, "warning", message)

    def cancelled(self) -> bool:
        if stopping.is_set():
            return True
        with connect() as conn:
            row = conn.execute("SELECT cancel_requested FROM videos WHERE id = ?", (self.video_id,)).fetchone()
        return row is None or bool(row["cancel_requested"])


def produce_next() -> bool:
    with connect() as conn:
        claimed = conn.execute(
            "UPDATE videos SET status = 'producing', error = NULL WHERE id ="
            " (SELECT id FROM videos WHERE status = 'queued' ORDER BY id LIMIT 1) RETURNING *"
        ).fetchall()  # reading every row is what commits the update
    if not claimed:
        return False
    video = claimed[0]
    progress = Progress(video["id"])
    try:
        _finish_render(video, produce(video, progress))
    except NeedsDecision as e:
        _hold(video["id"], e)
    except Cancelled:
        if not stopping.is_set():  # on shutdown, recover() queues it again at the next start
            _finish(video["id"], VideoStatus.CANCELLED)
    except StepFailed as e:
        _finish(video["id"], VideoStatus.FAILED, str(e))
    except Exception as e:
        log.exception("video %s failed", video["id"])
        _finish(video["id"], VideoStatus.FAILED, f"Unexpected error: {type(e).__name__}: {e}")
    return True


def _finish_render(video: sqlite3.Row, script: Script) -> None:
    with transaction() as conn:
        row = conn.execute("SELECT cancel_requested FROM videos WHERE id = ?", (video["id"],)).fetchone()
        if row["cancel_requested"]:  # a cancel that arrived in the last moment must still stop publishing
            raise Cancelled
        conn.execute("UPDATE videos SET has_files = 1, progress = 100 WHERE id = ?", (video["id"],))
        if video["mode"] != Mode.REVIEW and must_review(conn):
            set_status(conn, video["id"], VideoStatus.READY)
            _event(
                conn, video["id"], "info", f"Waits for you: the first {REVIEW_FIRST} videos are always reviewed"
            )
            notify(conn, NoticeKind.READY, "Video ready for review", script.title, video["id"])
        elif video["mode"] == Mode.PUBLISH:
            try:
                queue_publications(conn, video["id"])
            except RuleViolation as e:
                set_status(conn, video["id"], VideoStatus.READY, str(e))
                notify(conn, NoticeKind.UPLOAD_PROBLEM, "Not published", f"{script.title}\n{e}", video["id"])
        else:
            scheduled = video["mode"] == Mode.SCHEDULE
            set_status(conn, video["id"], VideoStatus.SCHEDULED if scheduled else VideoStatus.READY)
            title = "Video added to the schedule" if scheduled else "Video ready for review"
            notify(conn, NoticeKind.READY, title, script.title, video["id"])


def _hold(video_id: int, reason: NeedsDecision) -> None:
    with transaction() as conn:
        set_status(conn, video_id, VideoStatus.NEEDS_REVIEW, str(reason))
        conn.execute("UPDATE videos SET hold = ? WHERE id = ?", (reason.hold, video_id))
        _event(conn, video_id, "warning", str(reason))
        row = conn.execute("SELECT COALESCE(title, topic) FROM videos WHERE id = ?", (video_id,)).fetchone()
        notify(conn, NoticeKind.FAILED, "A video needs your decision", f"{row[0]}\n{reason}", video_id)


def publish_next() -> bool:
    with connect() as conn:
        video = conn.execute("SELECT * FROM videos WHERE status = 'publishing' ORDER BY id LIMIT 1").fetchone()
        if video is None:
            return False
        post = conn.execute(
            "SELECT * FROM publications WHERE video_id = ? AND status = 'pending' ORDER BY id LIMIT 1",
            (video["id"],),
        ).fetchone()
    if post is None:
        _settle(video["id"])
        return True
    target, settings, folder = Target(post["target"]), load_settings(), video_dir(video["id"])
    _record(post["id"], P.UPLOADING)
    Progress(video["id"]).step(f"Uploading to {target.replace('_', ' ')}", 100)
    try:
        result = publish(
            target,
            Post(
                file=folder / ("portrait.mp4" if target.is_portrait else "landscape.mp4"),
                thumbnail=folder / "thumbnail.jpg",
                text=_post_text(target, video),
                style=styles()[video["style_id"]],
                privacy=settings.youtube_privacy,
            ),
        )
    except StepFailed as e:
        _record(post["id"], P.FAILED, error=str(e))
    except PublishUncertain as e:
        _record(post["id"], P.UNVERIFIED, error=str(e))
    except Exception as e:
        log.exception("publishing video %s to %s failed", video["id"], target)
        _record(post["id"], P.UNVERIFIED, error=f"Unexpected error: {type(e).__name__}")
    else:
        _record(post["id"], P.PUBLISHED, result.remote_id, result.url, ai_label=result.ai_label)
        if result.warning:
            Progress(video["id"]).warn(result.warning)
    return True


def _post_text(target: Target, video: sqlite3.Row) -> PostText:
    chapters = [(c["title"], c["start"]) for c in json.loads(video["chapters"] or "[]")]
    links = list(dict.fromkeys(s.url for s in used_sources(video["id"])))
    return post_text(target, Script.model_validate_json(video["script"]), chapters, links, credits(video["id"]))


def _settle(video_id: int) -> None:
    """Sets the final status. Files are deleted only when every target is live."""
    with transaction() as conn:
        posts = conn.execute("SELECT * FROM publications WHERE video_id = ? ORDER BY id", (video_id,)).fetchall()
        states = {r["status"] for r in posts}
        if states == {P.PUBLISHED}:
            status = VideoStatus.PUBLISHED
        else:
            status = VideoStatus.PARTIAL if P.PUBLISHED in states else VideoStatus.FAILED
        delete = status is VideoStatus.PUBLISHED and load_settings().delete_after_publish
        set_status(conn, video_id, status, None if status is VideoStatus.PUBLISHED else "Some uploads failed")
        _report_uploads(conn, video_id, posts)
        if delete:
            conn.execute("UPDATE videos SET has_files = 0 WHERE id = ?", (video_id,))
    if delete:
        shutil.rmtree(video_dir(video_id), ignore_errors=True)


def _report_uploads(conn: sqlite3.Connection, video_id: int, posts: list[sqlite3.Row]) -> None:
    title = conn.execute("SELECT COALESCE(title, topic) FROM videos WHERE id = ?", (video_id,)).fetchone()[0]
    lines = [title]
    for post in posts:
        name = Target(post["target"]).label
        if post["status"] == P.PUBLISHED:
            lines.append(f"{name}: {post['url'] or 'live'}")
            if _unlabelled(post):
                lines.append(f"{name} has no AI label. Turn it on there yourself.")
        elif post["status"] == P.UNVERIFIED:
            lines.append(f"{name}: check the platform, it may already be live")
        else:
            lines.append(f"{name}: {post['error']}")
    if all(post["status"] == P.PUBLISHED and not _unlabelled(post) for post in posts):
        notify(conn, NoticeKind.LIVE, "Video is live", "\n".join(lines), video_id)
    else:
        notify(conn, NoticeKind.UPLOAD_PROBLEM, "Some uploads need you", "\n".join(lines), video_id)


def _unlabelled(post: sqlite3.Row) -> bool:
    """The platform refused the AI label. NULL means the post is older than this check."""
    return bool(post["ai_label"] == 0)


def _record(
    post_id: int,
    status: P,
    remote_id: str | None = None,
    url: str | None = None,
    error: str | None = None,
    ai_label: bool | None = None,
) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE publications SET status = ?, remote_id = ?, url = ?, error = ?, ai_label = ?, updated_at = ?"
            " WHERE id = ?",
            (status, remote_id, url, error, ai_label, now_iso(), post_id),
        )


def _finish(video_id: int, status: VideoStatus, error: str | None = None) -> None:
    with transaction() as conn:
        set_status(conn, video_id, status, error)
        if error:
            _event(conn, video_id, "error", error)
            row = conn.execute("SELECT COALESCE(title, topic) FROM videos WHERE id = ?", (video_id,)).fetchone()
            notify(conn, NoticeKind.FAILED, "Video failed", f"{row[0]}\n{error}", video_id)


def _event(conn: sqlite3.Connection, video_id: int, level: str, message: str) -> None:
    conn.execute(
        "INSERT INTO events (video_id, level, message, at) VALUES (?, ?, ?, ?)",
        (video_id, level, message, now_iso()),
    )


def _publisher_turn() -> bool:
    with connect() as conn:
        conn.execute("INSERT OR REPLACE INTO heartbeat VALUES (1, ?)", (now_iso(),))
    run_due_slot()
    return publish_next()


def _desk_turn() -> bool:
    """Small jobs that must not wait behind a long render."""
    if plan_next() or draw_next():
        return True
    delete_old_work()
    collect_due_stats()
    return False


def _telegram_turn() -> bool:
    try:
        return deliver_next()
    except TelegramBusy:
        stopping.wait(TELEGRAM_RETRY_SECONDS)
        return False


def _loop(turn: Callable[[], bool]) -> None:
    while not stopping.is_set():
        try:
            busy = turn()
        except Exception:
            log.exception("worker turn failed")
            busy = False
        if not busy:
            stopping.wait(IDLE_SECONDS)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its request lines include API keys in URLs
    migrate()
    with (get_config().data_dir / "worker.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)  # two workers would post twice
        recover()
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stopping.set())
        threads = [
            threading.Thread(target=_loop, args=(lambda: expand_batch() or produce_next(),)),
            threading.Thread(target=_loop, args=(_publisher_turn,)),
            threading.Thread(target=_loop, args=(_desk_turn,)),
            threading.Thread(target=_loop, args=(_telegram_turn,)),
        ]
        for t in threads:
            t.start()
        log.info("worker started")
        for t in threads:
            t.join()


if __name__ == "__main__":
    main()
