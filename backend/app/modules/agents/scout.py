"""Ranks topics. Code compares them with the channel; the model is asked only about the close calls."""

import random

from app.modules.agents.context import channel, joined, mood
from app.modules.agents.handoffs import Candidate, Pick, Repeats, Shortlist
from app.modules.agents.roles import Role
from app.modules.agents.runner import run_agent
from app.modules.content.catalog import Genre, Style, genres
from app.modules.content.similarity import Covered
from app.shared.errors import StepFailed

PER_CALL = 12  # more would not fit the scout's token ceiling
SPARE = 4
RECENT = 60


def pick_topics(prompt: str | None, count: int, style: Style, earlier: list[str]) -> list[Pick]:
    """The best new topics, best first. A single topic from the owner is only checked."""
    covered = Covered(earlier)
    if prompt and count == 1:
        pick, other = _scored(prompt, "", covered)
        if pick is None:
            raise StepFailed(f"Too close to an earlier video: '{other}'. Choose another angle.")
        return [pick]
    picks: list[Pick] = []
    other = ""
    for _ in range(-(-count // PER_CALL) + 1):
        left = count - len(picks)
        if left <= 0:
            break
        for candidate in _candidates(prompt, min(left, PER_CALL) + SPARE, style, earlier, picks):
            if len(picks) == count:
                break
            pick, close = _scored(candidate.topic, candidate.angle, covered)
            if pick:
                picks.append(pick)
                covered.add(pick.topic)
            other = close or other
    if not picks:
        raise StepFailed(f"Too close to an earlier video: '{other}'. Choose another angle.")
    return picks


def _candidates(
    prompt: str | None, count: int, style: Style, earlier: list[str], picks: list[Pick]
) -> list[Candidate]:
    return run_agent(
        Role.SCOUT,
        {
            "give_exactly": count,
            "master_topic": prompt,
            "genres": None if prompt else [f"{g.name}: {g.description}" for g in pick_genres(style, count)],
            "already_covered": [*(p.topic for p in picks), *earlier[:RECENT]],
        },
        Shortlist,
        fixed=joined(channel(), mood(style)),
    ).candidates


def _scored(topic: str, angle: str, covered: Covered) -> tuple[Pick | None, str]:
    """A pick, or the earlier video it repeats."""
    if other := covered.duplicate(topic):
        return None, other
    near = covered.nearest(topic)
    if near:
        verdict = run_agent(
            Role.SCOUT, {"new_topic": topic, "angle": angle, "earlier_videos": [t for _, t in near]}, Repeats
        )
        if verdict.repeats:
            return None, near[0][1]
    score = min(1.0, max(0.0, near[0][0])) if near else 0.0
    return Pick(topic=topic, angle=angle or topic[:300], dedupe_score=round(score, 2)), ""


def pick_genres(style: Style, count: int) -> list[Genre]:
    fitting = [genres()[g] for g in style.genres if g in genres()] or list(genres().values())
    return random.sample(fitting, min(count, len(fitting), 5))
