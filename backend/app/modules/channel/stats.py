"""Views of published posts and the channel's own totals, read from the platforms a few times a day."""

import sqlite3
from datetime import datetime, timedelta

import httpx

from app.modules.channel.schemas import ChannelTotals
from app.modules.publishing import facebook, youtube
from app.modules.publishing.dispatch import connected_platforms
from app.modules.publishing.http import call
from app.modules.publishing.targets import Target
from app.shared.clock import now, now_iso
from app.shared.db import connect
from app.shared.errors import StepFailed

EVERY = timedelta(hours=6)
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
YOUTUBE_BATCH = 50
FACEBOOK_LIMIT = 50


def collect_due_stats() -> None:
    """TikTok is missing on purpose: the permission this app has gives no view counts."""
    for platform, collect in (("youtube", _youtube), ("facebook", _facebook)):
        if platform not in connected_platforms() or not _due(platform):
            continue
        totals, error = ChannelTotals(), None
        try:
            with httpx.Client(timeout=30) as http:
                totals, error = collect(http)
        except StepFailed as e:
            error = str(e)
        with connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO channel_stats VALUES (?, ?, ?, ?)",
                (platform, totals.model_dump_json(), error, now_iso()),
            )


def _due(platform: str) -> bool:
    with connect() as conn:
        row = conn.execute("SELECT at FROM channel_stats WHERE platform = ?", (platform,)).fetchone()
    return row is None or now() - datetime.fromisoformat(row["at"]) > EVERY


def _youtube(http: httpx.Client) -> tuple[ChannelTotals, str | None]:
    auth = youtube.auth_header(http)
    for batch in _batches(_posts("youtube"), YOUTUBE_BATCH):
        ids = {p["remote_id"]: p["id"] for p in batch}
        reply = call(
            http, "YouTube statistics", "GET", f"{youtube.API}/videos",
            params={"part": "statistics", "id": ",".join(ids), "maxResults": YOUTUBE_BATCH}, headers=auth,
        )  # fmt: skip
        for item in reply.json().get("items", []):
            s = item["statistics"]
            _save(ids[item["id"]], int(s.get("viewCount", 0)), _count(s, "likeCount"), _count(s, "commentCount"))
    reply = call(
        http, "YouTube channel", "GET", f"{youtube.API}/channels",
        params={"part": "statistics", "mine": "true"}, headers=auth,
    )  # fmt: skip
    channel = reply.json()["items"][0]["statistics"]
    totals = ChannelTotals(followers=_count(channel, "subscriberCount"))
    try:
        year = _report(http, auth, 365, "estimatedMinutesWatched", "VIDEO_ON_DEMAND")
        totals.watch_hours_year = year // 60
        totals.shorts_views_90d = _report(http, auth, 90, "views", "SHORTS")
    except StepFailed as e:
        return (
            totals,
            f"Watch hours are missing: {e}. Turn on the YouTube Analytics API in your Google Cloud project.",
        )
    return totals, None


def _report(http: httpx.Client, auth: dict[str, str], days: int, metric: str, content: str) -> int:
    today = now().date()
    reply = call(
        http, "YouTube Analytics", "GET", ANALYTICS,
        params={
            "ids": "channel==MINE", "startDate": str(today - timedelta(days=days)), "endDate": str(today),
            "metrics": metric, "dimensions": "creatorContentType",
        },
        headers=auth,
    )  # fmt: skip
    return sum(int(row[1]) for row in reply.json().get("rows") or [] if row[0] == content)


def _facebook(http: httpx.Client) -> tuple[ChannelTotals, str | None]:
    page, token = facebook.page_and_token()
    auth = facebook.auth_header(token)
    missing = 0
    for post in _posts("facebook")[:FACEBOOK_LIMIT]:
        try:
            reply = call(
                http, "Facebook views", "GET", f"{facebook.GRAPH}/{post['remote_id']}",
                params={"fields": "views"}, headers=auth,
            )  # fmt: skip
            _save(post["id"], int(reply.json().get("views", 0)), None, None)
        except StepFailed:
            missing += 1  # a post the owner deleted must not hide the others
    reply = call(
        http,
        "Facebook Page",
        "GET",
        f"{facebook.GRAPH}/{page}",
        params={"fields": "followers_count"},
        headers=auth,
    )
    totals = ChannelTotals(followers=_count(reply.json(), "followers_count"))
    return totals, f"Facebook gave no view count for {missing} posts" if missing else None


def _posts(platform: str) -> list[sqlite3.Row]:
    targets = [t for t in Target if t.platform == platform]
    marks = ",".join("?" * len(targets))
    with connect() as conn:
        return conn.execute(
            f"SELECT id, remote_id FROM publications WHERE status = 'published' AND target IN ({marks})"  # noqa: S608
            " AND remote_id IS NOT NULL ORDER BY id DESC LIMIT 500",
            targets,
        ).fetchall()


def _save(publication_id: int, views: int, likes: int | None, comments: int | None) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO post_stats VALUES (?, ?, ?, ?, ?)",
            (publication_id, str(now().date()), views, likes, comments),
        )


def _batches(rows: list[sqlite3.Row], size: int) -> list[list[sqlite3.Row]]:
    return [rows[i : i + size] for i in range(0, len(rows), size)]


def _count(values: dict[str, object], key: str) -> int | None:
    return int(str(values[key])) if key in values else None
