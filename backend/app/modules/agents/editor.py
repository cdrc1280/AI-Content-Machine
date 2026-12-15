"""Judges the craft of a draft. Facts are the fact-checker's job."""

from app.modules.agents.context import channel, joined
from app.modules.agents.handoffs import Draft, Review, ids
from app.modules.agents.roles import Role
from app.modules.agents.runner import run_agent
from app.modules.facts.schemas import Claim


def review(
    draft: Draft, open_claims: list[Claim], earlier: list[dict[str, str]], bible: str, episode: str
) -> Review:
    known = ids(draft.segments) | {0}

    def problems(answer: Review) -> list[str]:
        unknown = sorted({f.segment_id for f in answer.fixes} - known)
        if unknown:
            return [f"These segments do not exist: {unknown}"]
        return [] if answer.passed or answer.fixes else ["A script that does not pass needs at least one fix"]

    answer = run_agent(
        Role.EDITOR,
        {
            "script_version": draft.version,
            "title": draft.title,
            "segments": [s.model_dump(include={"id", "text", "track"}) for s in draft.segments],
            # These are fixed anyway. The editor knows them so its own fixes do not fight them.
            "failed_fact_check": [{"segment_id": c.segment_id, "note": c.note} for c in open_claims],
            "last_scripts": earlier,
            "episode": episode or None,
        },
        Review,
        fixed=joined(channel(), bible),
        rule=problems,
    )
    return answer.model_copy(update={"script_version": draft.version})
