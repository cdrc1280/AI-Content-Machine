"""The stages of a video. Each result is stored before the next stage starts, so a retry never repeats one."""

from collections.abc import Callable
from enum import StrEnum

from pydantic import BaseModel

from app.modules.agents.roles import Role
from app.modules.videos.schemas import Hold, Problem, Stage, StageStatus
from app.shared.clock import now_iso
from app.shared.db import connect
from app.shared.errors import AnswerTooLong, Cancelled, InvalidAnswer, OutOfTokens, StepFailed, TimedOut


class StageName(StrEnum):
    RESEARCH = "research"
    SCRIPT = "script"
    FACT_CHECK = "fact_check"
    EDIT = "edit"
    SCENES = "scenes"
    METADATA = "metadata"
    RENDER = "render"


# What each stage is logged under in the usage log.
WORKER_OF: dict[StageName, str] = {
    StageName.RESEARCH: Role.RESEARCHER,
    StageName.SCRIPT: Role.SCRIPTWRITER,
    StageName.FACT_CHECK: Role.FACT_CHECKER,
    StageName.EDIT: Role.EDITOR,
    StageName.SCENES: Role.SCENE_WRITER,
    StageName.METADATA: Role.METADATA_WRITER,
    StageName.RENDER: "drawing",
}


# What the owner reads while a stage runs, and how far the video then is. Rendering reports its own steps.
STEPS: dict[StageName, tuple[str, int]] = {
    StageName.RESEARCH: ("Researching", 2),
    StageName.SCRIPT: ("Writing the script", 5),
    StageName.FACT_CHECK: ("Checking facts", 8),
    StageName.EDIT: ("Editing", 10),
    StageName.SCENES: ("Planning the shots", 12),
    StageName.METADATA: ("Writing the post text", 13),
}


class NeedsDecision(Exception):
    """The video stops until the owner decides. Nothing is lost."""

    def __init__(self, hold: Hold, message: str) -> None:
        super().__init__(message)
        self.hold = hold


PROBLEM_OF_HOLD = {
    Hold.CLAIMS: Problem.FACT_CHECK,
    Hold.CRITIC: Problem.CRITIC_LIMIT,
    Hold.BUDGET: Problem.BUDGET,
    Hold.TOKENS: Problem.BUDGET,
}


def run_stage[T: BaseModel](video_id: int, name: StageName, work: Callable[[], T], note: str | None = None) -> T:
    _set(video_id, name, StageStatus.RUNNING)
    if name in STEPS:
        with connect() as conn:
            conn.execute("UPDATE videos SET step = ?, progress = ? WHERE id = ?", (*STEPS[name], video_id))
    try:
        output = work()
    except Cancelled:
        _set(video_id, name, StageStatus.WAITING)
        raise
    except OutOfTokens as e:
        _set(video_id, name, StageStatus.STOPPED, str(e), Problem.BUDGET)
        raise NeedsDecision(Hold.TOKENS, str(e)) from e
    except NeedsDecision as e:
        stop_stage(video_id, name, e)
        raise
    except StepFailed as e:
        _set(video_id, name, StageStatus.FAILED, str(e), _problem(e))
        raise
    with connect() as conn:
        conn.execute(
            "UPDATE stages SET status = ?, output = ?, note = ?, problem = NULL, updated_at = ?"
            " WHERE video_id = ? AND name = ?",
            (StageStatus.DONE, output.model_dump_json(by_alias=True), note, now_iso(), video_id, name),
        )
    return output


def stop_stage(video_id: int, name: StageName, reason: NeedsDecision) -> None:
    _set(video_id, name, StageStatus.STOPPED, str(reason), PROBLEM_OF_HOLD[reason.hold])


def skip_stage(video_id: int, name: StageName, why: str) -> None:
    _set(video_id, name, StageStatus.SKIPPED, why)


def saved[T: BaseModel](video_id: int, name: StageName, kind: type[T]) -> T | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT output FROM stages WHERE video_id = ? AND name = ?", (video_id, name)
        ).fetchone()
    return kind.model_validate_json(row["output"]) if row and row["output"] else None


def is_over(video_id: int, name: StageName) -> bool:
    """Done, or skipped for good."""
    with connect() as conn:
        row = conn.execute(
            "SELECT status FROM stages WHERE video_id = ? AND name = ?", (video_id, name)
        ).fetchone()
    return row is not None and row["status"] in (StageStatus.DONE, StageStatus.SKIPPED)


def list_stages(video_id: int) -> list[Stage]:
    with connect() as conn:
        rows = {r["name"]: r for r in conn.execute("SELECT * FROM stages WHERE video_id = ?", (video_id,))}
        used = {
            r["purpose"]: r
            for r in conn.execute(
                "SELECT purpose, SUM(tokens_in + tokens_out) AS tokens, SUM(cost_usd) AS value FROM usage_log"
                " WHERE video_id = ? GROUP BY purpose",
                (video_id,),
            )
        }
    stages = []
    for name in StageName:
        row, use = rows.get(name), used.get(WORKER_OF[name])
        stages.append(
            Stage(
                name=name,
                status=StageStatus(row["status"]) if row else StageStatus.WAITING,
                tokens=use["tokens"] if use else 0,
                value_usd=round(use["value"], 2) if use else 0,
                note=row["note"] if row else None,
                problem=row["problem"] if row else None,
            )
        )
    return stages


def recover_stages() -> None:
    """After a crash nothing is running."""
    with connect() as conn:
        conn.execute("UPDATE stages SET status = ? WHERE status = ?", (StageStatus.WAITING, StageStatus.RUNNING))


def _set(
    video_id: int, name: StageName, status: StageStatus, note: str | None = None, problem: Problem | None = None
) -> None:
    """Keeps the last output: a stage that runs again for a new version may still need it."""
    with connect() as conn:
        conn.execute(
            "INSERT INTO stages (video_id, name, status, note, problem, updated_at) VALUES (?, ?, ?, ?, ?, ?)"
            " ON CONFLICT (video_id, name) DO UPDATE SET status = excluded.status, note = excluded.note,"
            " problem = excluded.problem, updated_at = excluded.updated_at",
            (video_id, name, status, note, problem, now_iso()),
        )


def _problem(error: StepFailed) -> Problem:
    if isinstance(error, TimedOut):
        return Problem.TIMEOUT
    if isinstance(error, InvalidAnswer):
        return Problem.INVALID_ANSWER
    return Problem.BUDGET if isinstance(error, AnswerTooLong) else Problem.OTHER
