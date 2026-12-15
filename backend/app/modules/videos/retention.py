"""Deletes the work folders of finished renders after the number of days set in Settings. Final files stay."""

import shutil
from datetime import timedelta

from app.modules.production.pipeline import WORK
from app.modules.settings.store import load_settings
from app.modules.videos.queries import video_dir
from app.shared.clock import now
from app.shared.db import connect


def delete_old_work() -> int:
    """Returns how many work folders went. A video that may still continue from its work folder keeps it."""
    limit = (now() - timedelta(days=load_settings().keep_work_days)).isoformat(timespec="seconds")
    with connect() as conn:
        rows = conn.execute(
            "SELECT id FROM videos WHERE status NOT IN ('queued', 'producing', 'needs_review') AND updated_at < ?",
            (limit,),
        ).fetchall()
    deleted = 0
    for row in rows:
        work = video_dir(row["id"]) / WORK
        if work.exists():
            shutil.rmtree(work, ignore_errors=True)
            deleted += 1
    return deleted
