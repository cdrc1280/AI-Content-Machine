"""From a topic to an approved script with shots and post text. Writer, checker and editor never share a call."""

from dataclasses import dataclass

from pydantic import BaseModel

from app.modules.agents import (
    editor,
    fact_checker,
    metadata_writer,
    researcher,
    scene_writer,
    scriptwriter,
)
from app.modules.agents.handoffs import Draft, FactReport, Fix, PostTexts, Review, Segment, Shot, ShotList, Track
from app.modules.content.catalog import Style
from app.modules.content.formats import Format
from app.modules.content.schemas import Scene, Script
from app.modules.facts import store as facts
from app.modules.facts.schemas import Claim, ClaimStatus, Source
from app.modules.looks.schemas import ArtStyleForm
from app.modules.series.story import Story, save_outcome
from app.modules.videos.queries import last_scripts, recent_titles
from app.modules.videos.schemas import Hold
from app.modules.videos.stages import NeedsDecision, StageName, is_over, run_stage, saved, skip_stage, stop_stage
from app.shared.db import connect

MAX_REVISIONS = 2


@dataclass(frozen=True)
class Job:
    video_id: int
    topic: str
    format: Format
    seconds: int
    style: Style
    language: str
    art: ArtStyleForm | None
    story: Story | None
    episode_id: int | None

    @property
    def fiction(self) -> bool:
        return self.story is not None and self.story.fiction


class Researched(BaseModel):
    angle: str


def make_script(job: Job) -> Script:
    _research(job)
    draft = approved_draft(job)
    shots = saved(job.video_id, StageName.SCENES, ShotList) or run_stage(
        job.video_id,
        StageName.SCENES,
        lambda: ShotList(shots=scene_writer.plan_shots(draft, job.style, job.art)),
    )
    texts = saved(job.video_id, StageName.METADATA, PostTexts) or run_stage(
        job.video_id, StageName.METADATA, lambda: metadata_writer.write_metadata(draft, job.language)
    )
    return assemble(draft, shots.shots, texts)


def skips_research(video_format: Format, known: list[Source], *, fiction: bool) -> str | None:
    """Why no research is needed, or None. A long video always gets its own."""
    if fiction:
        return "An invented story needs no research"
    if video_format is Format.SHORT and known:
        return f"Uses {len(known)} checked sources from earlier videos"
    return None


def _research(job: Job) -> None:
    video_id = job.video_id
    if is_over(video_id, StageName.RESEARCH):
        return
    known = facts.approved_sources(video_id, job.topic) if job.format is Format.SHORT else []
    if why := skips_research(job.format, known, fiction=job.fiction):
        facts.copy_sources(video_id, known)
        skip_stage(video_id, StageName.RESEARCH, why)
        return

    def work() -> Researched:
        found = researcher.research(job.topic, _angle(video_id), recent_titles(before=video_id), job.format)
        facts.save_found(video_id, found.claims)
        with connect() as conn:
            conn.execute("UPDATE videos SET angle = ? WHERE id = ?", (found.angle, video_id))
        return Researched(angle=found.angle)

    run_stage(video_id, StageName.RESEARCH, work)


def approved_draft(job: Job) -> Draft:
    """Write, check, judge. At most two revisions; after that the owner decides."""
    video_id = job.video_id
    draft = saved(video_id, StageName.SCRIPT, Draft) or _write(job)
    while True:
        open_claims = _fact_check(job, draft)
        review = _edit(job, draft, open_claims)
        happy = review.passed or _accepted(video_id)
        if not open_claims and happy:
            return draft
        if draft.version > MAX_REVISIONS:
            _stop(video_id, open_claims, review)
        fixes = [*claim_fixes(open_claims), *([] if happy else review.fixes)]
        draft = _revise(job, draft, fixes)


def claim_fixes(open_claims: list[Claim]) -> list[Fix]:
    why = {ClaimStatus.CONTRADICTED: "A source contradicts", ClaimStatus.UNSUPPORTED: "No source supports"}
    return [
        Fix(
            segment_id=c.segment_id or 0,
            instruction=f"{why[c.status]} '{c.text}'. {c.note} Remove it or replace it with what a claim states.",
        )
        for c in open_claims
    ]


def _stop(video_id: int, open_claims: list[Claim], review: Review) -> None:
    if open_claims:
        count = len(open_claims)
        reason = NeedsDecision(
            Hold.CLAIMS,
            f"{count} {'claim has' if count == 1 else 'claims have'} no source. "
            "Add a source or rewrite the script.",
        )
        stop_stage(video_id, StageName.FACT_CHECK, reason)
    else:
        reason = NeedsDecision(
            Hold.CRITIC,
            f"The editor still wants {len(review.fixes)} changes after {MAX_REVISIONS} revisions. "
            "Use the script as it is, or write a new one.",
        )
        stop_stage(video_id, StageName.EDIT, reason)
    raise reason


def _write(job: Job) -> Draft:
    draft = run_stage(job.video_id, StageName.SCRIPT, lambda: scriptwriter.write(_brief(job)))
    return _keep(job, draft)


def _revise(job: Job, draft: Draft, fixes: list[Fix]) -> Draft:
    revised = run_stage(
        job.video_id,
        StageName.SCRIPT,
        lambda: scriptwriter.revise(draft, fixes, _brief(job)),
        note=f"Revision {draft.version} of {MAX_REVISIONS}",
    )
    return _keep(job, revised)


def _keep(job: Job, draft: Draft) -> Draft:
    with connect() as conn:
        conn.execute("UPDATE videos SET title = ? WHERE id = ?", (draft.title, job.video_id))
    if job.episode_id:
        save_outcome(job.episode_id, draft)
    return draft


def _fact_check(job: Job, draft: Draft) -> list[Claim]:
    """The claims that are still open. An answer for this version is used again, with the owner's sources."""
    video_id = job.video_id
    report = saved(video_id, StageName.FACT_CHECK, FactReport)
    if report is None or report.script_version != draft.version:

        def work() -> FactReport:
            found = fact_checker.check(draft, facts.sources(video_id), fiction=job.fiction)
            facts.save_report(video_id, found)
            return found

        run_stage(video_id, StageName.FACT_CHECK, work)
    return facts.open_claims(video_id)


def _edit(job: Job, draft: Draft, open_claims: list[Claim]) -> Review:
    video_id, story = job.video_id, job.story
    review = saved(video_id, StageName.EDIT, Review)
    if review is None or review.script_version != draft.version:
        review = run_stage(
            video_id,
            StageName.EDIT,
            lambda: editor.review(
                draft,
                open_claims,
                last_scripts(video_id),
                story.bible if story else "",
                story.text if story else "",
            ),
        )
    return review


def _brief(job: Job) -> scriptwriter.Brief:
    story = job.story
    return scriptwriter.Brief(
        topic=job.topic,
        style=job.style,
        seconds=job.seconds,
        language=job.language,
        format=job.format,
        angle=_angle(job.video_id),
        sources=facts.sources(job.video_id),
        leave_out=facts.dropped(job.video_id),
        fiction=job.fiction,
        bible=story.bible if story else "",
        episode=story.text if story else "",
        rule=story.rule if story else scriptwriter.any_draft,
    )


def _angle(video_id: int) -> str:
    with connect() as conn:
        row = conn.execute("SELECT angle FROM videos WHERE id = ?", (video_id,)).fetchone()
    return row["angle"] or ""


def _accepted(video_id: int) -> bool:
    with connect() as conn:
        row = conn.execute("SELECT script_accepted FROM videos WHERE id = ?", (video_id,)).fetchone()
    return bool(row["script_accepted"])


def assemble(draft: Draft, shots: list[Shot], texts: PostTexts) -> Script:
    """The record that rendering and publishing work from."""
    by_segment = {s.segment_id: s for s in shots}

    def scene(segment: Segment) -> Scene:
        shot = by_segment[segment.id]
        return Scene(
            narration=segment.text,
            on_screen_text=shot.on_screen_text,
            search_query=shot.search_query,
            picture=shot.picture,
            chapter=segment.chapter,
        )

    return Script(
        title=texts.title,
        thumbnail_text=texts.thumbnail_texts[0],
        thumbnail_texts=texts.thumbnail_texts[1:],
        scenes=[scene(s) for s in draft.track(Track.MAIN)],
        short_scenes=[scene(s) for s in draft.track(Track.SHORT)],
        description=texts.description,
        tags=texts.tags,
        tiktok_caption=texts.tiktok_caption,
        facebook_caption=texts.facebook_caption,
        episode=draft.episode,
    )
