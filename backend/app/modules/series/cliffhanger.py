"""The rule that makes a series a series: every episode before the finale stops on an open question."""

import re
from collections.abc import Callable

from app.modules.agents.handoffs import Draft, Segment


def cliffhanger_problems(draft: Draft, *, finale: bool, last_hook: str) -> list[str]:
    notes = draft.episode
    if notes is None:
        return ["episode is missing: fill in picks_up, cliffhanger, summary and open_threads"]
    tracks = draft.tracks
    problems = []
    if finale:
        if notes.cliffhanger.strip():
            problems.append("This is the finale: leave cliffhanger empty and resolve the open threads")
    elif not notes.cliffhanger.strip():
        problems.append("cliffhanger is empty: every episode before the finale must end on one")
    else:
        if not notes.open_threads:
            problems.append("open_threads is empty, so the cliffhanger leaves nothing open")
        if not all(_ends_with(t, notes.cliffhanger) for t in tracks):
            problems.append(
                "The last segment of each version must end with the exact cliffhanger, with nothing after it"
            )
    if last_hook:
        if not notes.picks_up.strip():
            problems.append("picks_up is empty: the opening must answer or raise the last episode's hook")
        elif not all(_plain(notes.picks_up) in _plain(t[0].text) for t in tracks):
            problems.append("The first segment of each version must contain the exact picks_up words")
    return problems


def rule_for(*, finale: bool, last_hook: str) -> Callable[[Draft], list[str]]:
    return lambda draft: cliffhanger_problems(draft, finale=finale, last_hook=last_hook)


def _ends_with(segments: list[Segment], sentence: str) -> bool:
    return _plain(segments[-1].text).endswith(_plain(sentence))


def _plain(text: str) -> str:
    """Ignores case, spacing and punctuation, which models change without meaning to."""
    return " ".join(re.findall(r"\w+", text.lower()))
