"""Plans a whole season at once, so every hook has somewhere to go."""

import json

from app.modules.content.claude import ask_claude
from app.modules.costs.ledger import Account, charge_to
from app.modules.series.schemas import SeasonPlan
from app.shared.db import connect, transaction
from app.shared.errors import StepFailed

SYSTEM = """You plan series of short faceless videos. The season has one arc. Every episode has its own event and
its own question, moves the arc forward and cannot be swapped with another. Hooks are specific and honest: the next
episode really answers or raises them. A factual series uses only real, checkable subjects; an invented one never
uses real people. Never reuse existing characters or worlds."""


def plan_next() -> bool:
    """Plans one waiting series. Runs in the worker."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM series WHERE status = 'planning' ORDER BY id LIMIT 1").fetchone()
    if row is None:
        return False
    try:
        with charge_to(Account(series_id=row["id"])):
            plan = ask_claude(
                SYSTEM,
                f"Series: {row['name']}\nPremise: {row['premise']}\n"
                f"Kind: {'invented story' if row['fiction'] else 'factual'}\n"
                f"Plan exactly {row['episode_count']} episodes of about {row['duration']} seconds.",
                SeasonPlan,
                purpose="season plan",
                rule=lambda p: season_problems(p, row["episode_count"]),
            )
    except StepFailed as e:
        with connect() as conn:
            conn.execute("UPDATE series SET status = 'failed', error = ? WHERE id = ?", (str(e), row["id"]))
        return True
    with transaction() as conn:
        bible = plan.bible.model_dump_json()
        # The owner may have deleted the series while Claude was planning.
        if conn.execute(
            "UPDATE series SET status = 'ready', error = NULL, bible = ? WHERE id = ?", (bible, row["id"])
        ).rowcount:
            conn.executemany(
                "INSERT OR REPLACE INTO episodes (series_id, number, title, outline, planned_hook, threads)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (row["id"], n, e.title, e.outline, e.hook, json.dumps([]))
                    for n, e in enumerate(plan.episodes, 1)
                ],
            )
    return True


def season_problems(plan: SeasonPlan, count: int) -> list[str]:
    if len(plan.episodes) != count:
        return [f"episodes must hold exactly {count}, not {len(plan.episodes)}"]
    missing = [str(n) for n, e in enumerate(plan.episodes[:-1], 1) if not e.hook.strip()]
    if missing:
        return [f"Episodes {', '.join(missing)} need a hook"]
    return ["The finale must not have a hook"] if plan.episodes[-1].hook.strip() else []
