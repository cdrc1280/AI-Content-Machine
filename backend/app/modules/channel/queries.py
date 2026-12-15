"""How the channel is doing, and how far it is from earning."""

from datetime import date

from app.modules.channel.schemas import Channel, ChannelTotals, DayViews, Goal, Program, TopPost
from app.shared.clock import now
from app.shared.db import connect

# https://blog.youtube/news-and-events/youtube-partner-program-updates-2027-new-opportunities-earn/
YOUTUBE_RAISE = date(2027, 2, 1)
LATEST = "s.day = (SELECT MAX(day) FROM post_stats WHERE publication_id = s.publication_id)"


def get_channel() -> Channel:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM channel_stats ORDER BY platform").fetchall()
        top = conn.execute(
            f"SELECT v.id AS video_id, COALESCE(v.title, v.topic) AS title, p.target, p.url, s.views, s.likes,"  # noqa: S608
            f" s.comments FROM post_stats s JOIN publications p ON p.id = s.publication_id"
            f" JOIN videos v ON v.id = p.video_id WHERE {LATEST} ORDER BY s.views DESC LIMIT 10"
        ).fetchall()
        total = conn.execute(f"SELECT COALESCE(SUM(s.views), 0) FROM post_stats s WHERE {LATEST}").fetchone()[0]  # noqa: S608
        days = conn.execute(
            "SELECT day, SUM(views) AS views FROM post_stats GROUP BY day ORDER BY day DESC LIMIT 30"
        ).fetchall()
    totals = {r["platform"]: ChannelTotals.model_validate_json(r["body"]) for r in rows}
    return Channel(
        programs=programs(totals, now().date()),
        problems=[r["error"] for r in rows if r["error"]],
        updated_at=max((r["at"] for r in rows), default=None),
        total_views=total,
        days=[DayViews(**dict(d)) for d in reversed(days)],
        top=[TopPost(**dict(t)) for t in top],
    )


def programs(totals: dict[str, ChannelTotals], today: date) -> list[Program]:
    """The platforms' published numbers. Each channel is also reviewed by hand, so reaching them is no promise."""
    youtube = totals.get("youtube", ChannelTotals())
    raised = today >= YOUTUBE_RAISE
    hours, shorts = (8_000, 20_000_000) if raised else (4_000, 10_000_000)
    change = "" if raised else " From 1 February 2027 new channels need 8,000 hours or 20 million Shorts views."
    return [
        _program(
            "youtube",
            "YouTube fan funding",
            [Goal(label="Subscribers", now=youtube.followers, needed=500)],
            [
                Goal(label="Watch hours, 12 months", now=youtube.watch_hours_year, needed=3_000),
                Goal(label="Shorts views, 90 days", now=youtube.shorts_views_90d, needed=3_000_000),
            ],
            "Also needs 3 public uploads in the last 90 days.",
        ),
        _program(
            "youtube",
            "YouTube ad revenue",
            [Goal(label="Subscribers", now=youtube.followers, needed=1_000)],
            [
                Goal(label="Watch hours, 12 months", now=youtube.watch_hours_year, needed=hours),
                Goal(label="Shorts views, 90 days", now=youtube.shorts_views_90d, needed=shorts),
            ],
            f"Repetitive or mass-produced videos are refused even above these numbers.{change}",
        ),
        _program(
            "tiktok",
            "TikTok Creator Rewards",
            [
                Goal(label="Followers", now=None, needed=10_000),
                Goal(label="Video views, 30 days", now=None, needed=100_000),
            ],
            [],
            "Only in some countries, and only for videos over one minute. Check the numbers in the TikTok app.",
        ),
        _program(
            "facebook",
            "Facebook content monetization",
            [],
            [],
            "By invitation; Meta publishes no numbers. Ask for access in the Monetization tab of your dashboard.",
        ),
    ]


def _program(platform: str, name: str, goals: list[Goal], either: list[Goal], note: str) -> Program:
    reached = bool(goals) and all(_met(g) for g in goals) and (not either or any(_met(g) for g in either))
    return Program(platform=platform, name=name, goals=goals, either=either, reached=reached, note=note)


def _met(goal: Goal) -> bool:
    return goal.now is not None and goal.now >= goal.needed
