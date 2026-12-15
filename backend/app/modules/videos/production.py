"""Takes one claimed video from topic to finished files. Each stage is stored, so a retry skips what is done."""

import json
import sqlite3
from dataclasses import dataclass
from typing import Protocol

from app.modules.content.catalog import styles
from app.modules.content.claude import stoppable
from app.modules.content.formats import Format
from app.modules.content.schemas import Script
from app.modules.costs.budget import estimate, over_cap
from app.modules.costs.ledger import Account, charge_to
from app.modules.licenses.store import save_assets
from app.modules.looks.schemas import AvatarForm
from app.modules.looks.store import avatar_frames, get_art_style
from app.modules.production.pipeline import Art, Job, Rendered, drawings_left, render
from app.modules.series.story import Story, story_for
from app.modules.settings.schemas import AppSettings
from app.modules.settings.store import load_settings
from app.modules.videos.queries import video_dir
from app.modules.videos.schemas import AiUse, Hold
from app.modules.videos.script_stages import Job as ScriptJob
from app.modules.videos.script_stages import make_script
from app.modules.videos.stages import NeedsDecision, StageName, is_over, run_stage
from app.shared.db import connect
from app.shared.errors import Cancelled


class Reporter(Protocol):
    def step(self, name: str, progress: int) -> None: ...
    def warn(self, message: str) -> None: ...
    def cancelled(self) -> bool: ...


@dataclass(frozen=True)
class Plan:
    video: sqlite3.Row
    settings: AppSettings
    report: Reporter
    story: Story | None
    art: Art | None
    avatar: AvatarForm | None


def produce(video: sqlite3.Row, report: Reporter) -> Script:
    story = story_for(video["episode_id"]) if video["episode_id"] else None
    plan = _plan(video, report, story)
    with charge_to(Account(video["id"], story.series_id if story else None)), stoppable(report.cancelled):
        script = _script(plan)
        _stop_if_cancelled(plan)
        job = _job(plan, script)

        def work() -> Rendered:
            _stay_in_budget(plan, job)
            return render(job)

        rendered = run_stage(video["id"], StageName.RENDER, work)
    _save_result(plan, rendered)
    return script


def _plan(video: sqlite3.Row, report: Reporter, story: Story | None) -> Plan:
    settings = load_settings()
    avatar: AvatarForm | None = None
    art: Art | None = None
    if video["art_style_id"]:
        frames: tuple[str, str] | None = None
        if video["avatar_look_id"]:
            avatar, closed, talking = avatar_frames(video["avatar_look_id"])
            frames = (closed, talking)
            settings = settings.model_copy(update={"language": avatar.language})
        art = Art(get_art_style(video["art_style_id"]), story.cast if story else "", frames)
    return Plan(video, settings, report, story, art, avatar)


def _script(plan: Plan) -> Script:
    """The saved script, with the owner's edits, or a new one from the team."""
    video = plan.video
    if is_over(video["id"], StageName.METADATA) and video["script"]:
        return Script.model_validate_json(video["script"])
    script = make_script(
        ScriptJob(
            video_id=video["id"],
            topic=video["topic"],
            format=Format(video["format"]),
            seconds=video["duration"],
            style=styles()[video["style_id"]],
            language=plan.settings.language,
            art=plan.art.style if plan.art else None,
            story=plan.story,
            episode_id=video["episode_id"],
        )
    )
    with connect() as conn:
        conn.execute(
            "UPDATE videos SET script = ?, title = ? WHERE id = ?",
            (script.model_dump_json(), script.title, video["id"]),
        )
    return script


def _stay_in_budget(plan: Plan, job: Job) -> None:
    video_id = plan.video["id"]
    with connect() as conn:
        row = conn.execute("SELECT budget_cap_usd FROM videos WHERE id = ?", (video_id,)).fetchone()
    cap = row["budget_cap_usd"] or plan.settings.budget_cap_usd
    expected = estimate(video_id, drawings_left(job))
    if over_cap(expected, cap):
        raise NeedsDecision(
            Hold.BUDGET,
            f"This video would use more of your Claude plan than you allow per video (${expected:.2f} of use,"
            f" limit ${cap:.2f}). You are not charged. Raise the limit to go on.",
        )
    plan.report.step("Checked against your plan limit for one video", 14)


def _job(plan: Plan, script: Script) -> Job:
    return Job(
        script=script,
        style=styles()[plan.video["style_id"]],
        settings=plan.settings,
        out_dir=video_dir(plan.video["id"]),
        report=plan.report,
        should_stop=plan.report.cancelled,
        art=plan.art,
        voice=plan.avatar.voice if plan.avatar else "",
        pace=plan.avatar.pace if plan.avatar else 0,
    )


def _save_result(plan: Plan, rendered: Rendered) -> None:
    video_id = plan.video["id"]
    save_assets(video_id, rendered.assets)
    use = AiUse(
        script=f"Claude {plan.settings.claude_model}",
        voice=f"Edge TTS {plan.avatar.voice if plan.avatar else plan.settings.voice}",
        pictures="Drawn by Claude" if plan.art else None,
        narrator=plan.avatar.name if plan.avatar else None,
    )
    chapters = json.dumps([{"title": title, "start": start} for title, start in rendered.chapters])
    with connect() as conn:
        conn.execute(
            "UPDATE videos SET ai_use = ?, chapters = ?, thumbnail = 1 WHERE id = ?",
            (use.model_dump_json(), chapters, video_id),
        )


def _stop_if_cancelled(plan: Plan) -> None:
    if plan.report.cancelled():
        raise Cancelled
