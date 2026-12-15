"""Gives an episode what the earlier ones established, and stores what it adds."""

import json
from collections.abc import Callable
from dataclasses import dataclass

from app.modules.agents.handoffs import Draft
from app.modules.series.cliffhanger import rule_for
from app.modules.series.schemas import Bible
from app.shared.db import connect
from app.shared.errors import StepFailed


@dataclass(frozen=True)
class Story:
    series_id: int
    bible: str  # the same for every episode
    text: str  # what this episode has to know and do
    cast: str
    fiction: bool
    rule: Callable[[Draft], list[str]]


def story_for(episode_id: int) -> Story:
    with connect() as conn:
        episode = conn.execute("SELECT * FROM episodes WHERE id = ?", (episode_id,)).fetchone()
        series = conn.execute("SELECT * FROM series WHERE id = ?", (episode["series_id"],)).fetchone()
        earlier = conn.execute(
            "SELECT * FROM episodes WHERE series_id = ? AND number < ? ORDER BY number",
            (series["id"], episode["number"]),
        ).fetchall()
    untold = [str(e["number"]) for e in earlier if not e["summary"]]
    if untold:
        raise StepFailed(f"Episode {', '.join(untold)} has no script yet. Make it first, then try this one again.")
    bible = Bible.model_validate_json(series["bible"])
    finale = episode["number"] == series["episode_count"]
    last_hook = earlier[-1]["hook"] if earlier else ""
    threads = json.loads(earlier[-1]["threads"]) if earlier else []
    fixed = [
        f"Series '{series['name']}', {series['episode_count']} episodes: {series['premise']}",
        f"Narrator: {bible.narrator}",
        f"Characters: {'; '.join(bible.characters) or 'none'}",
        f"Season arc: {bible.arc}",
    ]
    lines = [
        f"Episode {episode['number']} of {series['episode_count']}",
        "Earlier episodes:\n" + ("\n".join(f"{e['number']}. {e['summary']}" for e in earlier) or "none"),
        f"Open threads: {'; '.join(threads) or 'none'}",
        f"This episode: {episode['title']}. {episode['outline']}",
        "Episode rules: fill in episode. Stay consistent with everything above.",
    ]
    if last_hook:
        lines.append(
            f"The last episode ended on: '{last_hook}'. The first segment of each version answers or raises it."
        )
    if finale:
        lines.append("This is the finale: resolve every open thread and leave cliffhanger empty.")
    else:
        lines.append(
            f"End every version on an unresolved cliffhanger about: {episode['planned_hook']}. Nothing follows it."
        )
    return Story(
        series_id=series["id"],
        bible="\n".join(fixed),
        text="\n".join(lines),
        cast="; ".join(bible.characters),
        fiction=bool(series["fiction"]),
        rule=rule_for(finale=finale, last_hook=last_hook),
    )


def save_outcome(episode_id: int, draft: Draft) -> None:
    if draft.episode is None:
        return
    notes = draft.episode
    with connect() as conn:
        conn.execute(
            "UPDATE episodes SET summary = ?, threads = ?, hook = ? WHERE id = ?",
            (notes.summary, json.dumps(notes.open_threads), notes.cliffhanger, episode_id),
        )
