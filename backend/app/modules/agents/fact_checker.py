"""Judges a finished draft against stored sources. It is a separate call and returns verdicts only."""

from app.modules.agents.handoffs import Draft, FactReport, ids
from app.modules.agents.roles import Role
from app.modules.agents.runner import run_agent
from app.modules.facts.schemas import Source


def check(draft: Draft, sources: list[Source], *, fiction: bool) -> FactReport:
    cited = {i for s in draft.segments for i in s.claim_ids}

    known = ids(draft.segments) | {0}

    def problems(report: FactReport) -> list[str]:
        unknown = sorted({r.segment_id for r in report.results} - known)
        if unknown:
            return [f"These segments do not exist: {unknown}"]
        missing = sorted(cited - {r.claim_id for r in report.results})
        return [f"These cited claims have no result: {missing}"] if missing else []

    report = run_agent(
        Role.FACT_CHECKER,
        {
            "invented_story": fiction,
            "script_version": draft.version,
            "segments": [
                {"id": 0, "text": draft.title, "claim_ids": []},
                *(s.model_dump(include={"id", "text", "claim_ids"}) for s in draft.segments),
            ],
            "claims": [
                {"id": s.id, "text": s.statement, "source": s.title, "excerpt": s.excerpt or s.statement}
                for s in sources
            ],
        },
        FactReport,
        rule=problems,
    )
    return report.model_copy(update={"script_version": draft.version})
