"""Writes the script, and later changes only the segments that need it."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.modules.agents.context import channel, joined, mood
from app.modules.agents.handoffs import ChapterText, Draft, Fix, LongPlan, Revision, Segment, Track, Written, ids
from app.modules.agents.roles import Role
from app.modules.agents.runner import run_agent
from app.modules.content.catalog import Style
from app.modules.content.formats import RULES, Format
from app.modules.facts.schemas import Source

FICTION = """This is an invented story. Invent freely inside it and leave claim_ids empty, but never present an
invented event, person or statistic as real, and never use real people as characters."""

WORDS_PER_SECOND = 2.5
SHORT_SECONDS = 30
WORDS_PER_LONG_SEGMENT = 45


def any_draft(_: Draft) -> list[str]:
    return []


@dataclass(frozen=True)
class Brief:
    """Everything a script is written from."""

    topic: str
    style: Style
    seconds: int
    language: str
    format: Format = Format.STANDARD
    angle: str = ""
    sources: list[Source] = field(default_factory=list)
    leave_out: list[str] = field(default_factory=list)
    fiction: bool = False
    bible: str = ""  # the same for every episode
    episode: str = ""  # what this episode has to know and do
    rule: Callable[[Draft], list[str]] = any_draft

    @property
    def fixed(self) -> str:
        return joined(
            FICTION if self.fiction else "", channel(), mood(self.style), f"Language: {self.language}", self.bible
        )

    @property
    def claims(self) -> list[dict[str, Any]]:
        """The writer needs the facts, not where they are from."""
        return [{"id": s.id, "text": s.statement} for s in self.sources]


def write(brief: Brief) -> Draft:
    if RULES[brief.format].chapters:
        return _write_long(brief)
    written = run_agent(
        Role.SCRIPTWRITER,
        _task(brief) | {"write": _lengths(brief), "ending": _ending(brief)},
        Written,
        fixed=brief.fixed,
        rule=lambda w: _problems(_draft(w, brief), brief),
    )
    return _draft(written, brief)


def revise(draft: Draft, fixes: list[Fix], brief: Brief) -> Draft:
    """Only the segments named in the fixes can change."""
    named = {f.segment_id for f in fixes}
    revision = run_agent(
        Role.SCRIPTWRITER,
        {
            "title": draft.title,
            "segments": [s.model_dump(include={"id", "text", "claim_ids", "track"}) for s in draft.segments],
            "claims": brief.claims,
            "fixes": [f.model_dump() for f in fixes],
            "return": "only the segments you change, with the same ids and tracks",
            "episode_rules": brief.episode or None,
        },
        Revision,
        fixed=brief.fixed,
        rule=lambda r: _revision_problems(r, draft, named, brief),
    )
    return _revised(draft, revision)


def _revised(draft: Draft, revision: Revision) -> Draft:
    new = {s.id: s for s in revision.segments}
    segments = [
        s.model_copy(update={"text": new[s.id].text, "claim_ids": new[s.id].claim_ids}) if s.id in new else s
        for s in draft.segments
    ]
    return draft.model_copy(
        update={
            "version": draft.version + 1,
            "title": revision.title or draft.title,
            "episode": revision.episode or draft.episode,
            "segments": segments,
        }
    )


def _revision_problems(revision: Revision, draft: Draft, named: set[int], brief: Brief) -> list[str]:
    extra = ids(revision.segments) - named
    if extra:
        return [f"Segments {sorted(extra)} were not named in a fix. Leave them out."]
    if not revision.segments and revision.title is None:
        return ["Nothing was changed"]
    return _problems(_revised(draft, revision), brief)


def _write_long(brief: Brief) -> Draft:
    """A long script is planned first, then written one chapter at a time, so every chapter stays full length."""
    count = RULES[brief.format].chapters
    plan = run_agent(
        Role.SCRIPTWRITER,
        _task(brief)
        | {
            "write": f"The plan of a {brief.seconds // 60}-minute video in exactly {count} chapters. Give every "
            "chapter its own question and its own claims; no chapter repeats another.",
        },
        LongPlan,
        fixed=brief.fixed,
        rule=lambda p: _plan_problems(p, count, brief),
    )
    words = round(brief.seconds * WORDS_PER_SECOND / len(plan.chapters))
    segments: list[Segment] = []
    for n, chapter in enumerate(plan.chapters, 1):
        last = n == len(plan.chapters)
        opener = plan.episode.picks_up if n == 1 and plan.episode else ""
        written = run_agent(
            Role.SCRIPTWRITER,
            {
                "video": plan.title,
                "chapters": [f"{i}. {c.title}: {c.covers}" for i, c in enumerate(plan.chapters, 1)],
                "write": f"Chapter {n}, '{chapter.title}', in {max(2, round(words / WORDS_PER_LONG_SEGMENT))} "
                f"segments, about {words} words in total",
                "claims": [c for c in brief.claims if c["id"] in chapter.claim_ids],
                "do_not_say": brief.leave_out or None,
                "the_narrator_just_said": " ".join(s.text for s in segments)[-1500:] or None,
                "first_segment_contains_exactly": opener or None,
                "ending": _ending(brief, plan) if last else "Lead into the next chapter.",
            },
            ChapterText,
            fixed=brief.fixed,
            rule=_chapter_rule(brief, plan, segments, opener, last),
        )
        segments = _with_chapter(segments, written, chapter.title)
    return _assemble(plan, segments)


def _plan_problems(plan: LongPlan, count: int, brief: Brief) -> list[str]:
    if len(plan.chapters) != count:
        return [f"chapters must hold exactly {count}"]
    if brief.episode and plan.episode is None:
        return ["episode is missing"]
    return _unknown_claims([i for c in plan.chapters for i in c.claim_ids], brief)


def _chapter_rule(
    brief: Brief, plan: LongPlan, before: list[Segment], opener: str, last: bool
) -> Callable[[ChapterText], list[str]]:
    def rule(chapter: ChapterText) -> list[str]:
        if opener and opener.lower() not in chapter.segments[0].text.lower():
            return [f"The first segment must contain exactly: {opener}"]
        problems = _unknown_claims([i for s in chapter.segments for i in s.claim_ids], brief)
        return problems or (brief.rule(_assemble(plan, _with_chapter(before, chapter, ""))) if last else [])

    return rule


def _with_chapter(before: list[Segment], chapter: ChapterText, title: str) -> list[Segment]:
    """Numbers the segments through and marks where the chapter starts."""
    return [
        *before,
        *(
            s.model_copy(update={"id": len(before) + n, "track": Track.MAIN, "chapter": title if n == 1 else ""})
            for n, s in enumerate(chapter.segments, 1)
        ),
    ]


def _assemble(plan: LongPlan, segments: list[Segment]) -> Draft:
    return Draft(title=plan.title, summary=plan.summary, segments=segments, episode=plan.episode)


def _draft(written: Written, brief: Brief) -> Draft:
    """Numbers the segments, so every id is there once whatever the model wrote."""
    rules = RULES[brief.format]
    segments = []
    for n, s in enumerate(written.segments, 1):
        track = s.track if rules.landscape and rules.portrait else Track.SHORT if rules.portrait else Track.MAIN
        segments.append(s.model_copy(update={"id": n, "track": track, "chapter": ""}))
    return Draft(**written.model_dump(exclude={"segments"}), segments=segments)


def _problems(draft: Draft, brief: Brief) -> list[str]:
    rules = RULES[brief.format]
    problems = _unknown_claims([i for s in draft.segments for i in s.claim_ids], brief)
    if rules.landscape and len(draft.track(Track.MAIN)) < 2:
        problems.append("The main version needs at least 2 segments")
    if rules.portrait and len(draft.track(Track.SHORT)) < 2:
        problems.append("The short version needs at least 2 segments with track short")
    return [*problems, *brief.rule(draft)]


def _unknown_claims(used: list[int], brief: Brief) -> list[str]:
    unknown = sorted(set(used) - {s.id for s in brief.sources})
    return [f"These claim ids do not exist: {unknown}"] if unknown else []


def _task(brief: Brief) -> dict[str, Any]:
    return {
        "topic": brief.topic,
        "angle": brief.angle or None,
        "claims": brief.claims,
        "do_not_say": brief.leave_out or None,
        "episode": brief.episode or None,
    }


def _lengths(brief: Brief) -> str:
    words = round(brief.seconds * WORDS_PER_SECOND)
    if brief.format is Format.SHORT:
        return f"{max(3, round(brief.seconds / 9))} segments with track short, about {words} words in total"
    short = round(min(brief.seconds, SHORT_SECONDS) * WORDS_PER_SECOND)
    return (
        f"{max(3, round(brief.seconds / 10))} segments with track main, about {words} words in total. Then a "
        f"tighter standalone version: 3 or 4 segments with track short, about {short} words in total"
    )


def _ending(brief: Brief, plan: LongPlan | None = None) -> str:
    if not brief.episode:
        return "End with a short, natural invitation to follow."
    if plan and plan.episode and plan.episode.cliffhanger:
        return f"The last sentence of the last segment is exactly: {plan.episode.cliffhanger}"
    return "Follow the episode rules for the first and last sentences. No invitation to follow."
