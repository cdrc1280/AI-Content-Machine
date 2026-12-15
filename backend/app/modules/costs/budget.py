"""The budget rules: a call needs tokens left, and a render starts only when its estimate fits the cap."""

from app.modules.costs.ledger import current_video, spent
from app.modules.settings.store import load_settings
from app.shared.db import connect
from app.shared.errors import OutOfTokens

# Used until this studio has drawn enough pictures to know its own average.
FIRST_GUESS_PER_DRAWING_USD = 0.08


def estimate(video_id: int, drawings_left: int) -> float:
    """What the video has used so far plus the pictures still to draw. Voice, footage and rendering are free."""
    return round(spent(video_id) + drawings_left * _average_drawing(), 2)


def over_cap(estimated: float, cap: float) -> bool:
    return estimated > cap


def _average_drawing() -> float:
    with connect() as conn:
        row = conn.execute(
            "SELECT AVG(cost_usd) FROM (SELECT cost_usd FROM usage_log"
            " WHERE purpose = 'drawing' AND cost_usd > 0 ORDER BY id DESC LIMIT 50)"
        ).fetchone()
    return float(row[0] or FIRST_GUESS_PER_DRAWING_USD)


def tokens_used(video_id: int) -> int:
    """What the roles read and wrote for this video. Cached context is left out: it is nearly free."""
    with connect() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(tokens_in + tokens_out), 0) FROM usage_log"
            " WHERE video_id = ? AND purpose != 'drawing'",
            (video_id,),
        ).fetchone()
    return int(row[0])


def token_budget(video_id: int) -> int:
    with connect() as conn:
        row = conn.execute("SELECT token_budget FROM videos WHERE id = ?", (video_id,)).fetchone()
    return int((row and row["token_budget"]) or load_settings().token_budget)


def require_tokens(wanted: int) -> None:
    """Stops before a call whose answer may not fit in what the current video has left."""
    video_id = current_video()
    if video_id is None:
        return
    used, budget = tokens_used(video_id), token_budget(video_id)
    if used + wanted > budget:
        raise OutOfTokens(f"This video used {used:,} of its {budget:,} tokens. Give it more to go on.")
