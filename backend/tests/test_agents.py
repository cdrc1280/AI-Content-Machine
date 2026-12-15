"""The team: what it hands over, when it stops, and what it costs."""

from typing import Any

import pytest
from conftest import Team, found_claim
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import worker
from app.modules.agents import fact_checker, scene_writer, scout
from app.modules.agents.handoffs import (
    Draft,
    FactReport,
    PostTexts,
    Research,
    Review,
    Revision,
    Segment,
    Shortlist,
    ShotList,
    Written,
)
from app.modules.agents.roles import Role, role_config, role_prompt
from app.modules.content.catalog import styles
from app.modules.content.formats import Format
from app.modules.content.numbers import foreign_numbers
from app.modules.production.pipeline import Rendered
from app.modules.settings.schemas import AppSettings
from app.modules.settings.store import save_settings
from app.modules.videos import actions, production
from app.modules.videos.queries import get_video
from app.modules.videos.schemas import Hold, NewBatch, Problem, StageStatus, VideoDetail, VideoStatus
from app.shared.db import connect
from app.shared.errors import StepFailed, TimedOut

S = VideoStatus


@pytest.fixture
def make(monkeypatch: pytest.MonkeyPatch, connected: None, team: Team) -> object:
    monkeypatch.setattr(production, "render", lambda _: Rendered())
    monkeypatch.setattr("app.modules.content.claude.time.sleep", lambda _: None)

    def _make(video_format: Format = Format.STANDARD, topic: str = "Octopus") -> VideoDetail:
        actions.create_batch(NewBatch(prompt=topic, style_id="nature_epic", format=video_format))
        assert worker.expand_batch()
        worker.produce_next()
        with connect() as conn:
            return get_video(conn.execute("SELECT MAX(id) FROM videos").fetchone()[0])

    return _make


def log() -> list[dict[str, Any]]:
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM usage_log WHERE provider = 'claude' ORDER BY id")]


def stage(video: VideoDetail, name: str) -> Any:
    return next(s for s in video.stages if s.name == name)


@pytest.mark.parametrize(
    ("handoff", "broken"),
    [
        (Shortlist, {"candidates": []}),
        (Research, {"angle": "a", "claims": [found_claim(1) | {"source_url": "not a page"}] * 3}),
        (Research, {"angle": "a", "claims": [{k: v for k, v in found_claim(1).items() if k != "excerpt"}] * 3}),
        (Written, {"title": "t", "summary": "s", "segments": [{"id": 1, "text": "", "claim_ids": []}] * 2}),
        (FactReport, {"script_version": 1, "results": [{"segment_id": 1, "statement": "x", "status": "fine"}]}),
        (FactReport, {"script_version": 1, "results": [], "segments": []}),
        (Review, {"script_version": 1, "fixes": []}),
        (Revision, {"segments": [{"id": 1}]}),
        (ShotList, {"shots": [{"segment_id": 1, "on_screen_text": "", "search_query": "", "picture": ""}]}),
        (PostTexts, {"title": "t" * 101, "description": "d", "tags": ["a"]}),
    ],
)
def test_every_handoff_rejects_a_malformed_answer(handoff: Any, broken: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        handoff.model_validate(broken)


def test_a_malformed_answer_is_sent_back_once_and_then_fails_the_stage(make, team: Team) -> None:
    team.answers["editor"] = lambda _: {"pass": "maybe"}
    video = make()
    assert team.count("editor") == 2
    assert "rejected" in team.calls[-1][1]["_problems"] or "Fix these problems" in team.calls[-1][1]["_problems"]
    assert video.status is S.FAILED
    assert (stage(video, "edit").status, stage(video, "edit").problem) == (
        StageStatus.FAILED, Problem.INVALID_ANSWER,
    )  # fmt: skip


def test_a_good_second_answer_is_used(make, team: Team) -> None:
    good = team.answers["scene_writer"]
    answers = iter([lambda _: {"shots": []}, good])
    team.answers["scene_writer"] = lambda task: next(answers)(task)
    assert make().status is S.READY
    assert [r["status"] for r in log() if r["purpose"] == "scene_writer"] == ["rejected", "ok"]


def never_pass(task: dict[str, Any]) -> dict[str, Any]:
    fixes = [{"segment_id": 1, "instruction": "Open on the third heart"}]
    return {"script_version": task["script_version"], "pass": False, "fixes": fixes}


def test_a_script_that_keeps_failing_stops_after_two_revisions(make, team: Team) -> None:
    team.answers["editor"] = never_pass
    video = make()
    assert (video.status, video.hold) == (S.NEEDS_REVIEW, Hold.CRITIC)
    assert (team.count("scriptwriter"), team.count("editor"), team.count("fact_checker")) == (3, 3, 3)
    assert team.count("scene_writer") == 0
    assert video.editor_notes == ["Open on the third heart"]
    assert stage(video, "edit").problem is Problem.CRITIC_LIMIT


def test_the_owner_can_overrule_the_editor_but_not_the_facts(make, team: Team) -> None:
    team.answers["editor"] = never_pass
    video = make()
    actions.accept_script(video.id)
    worker.produce_next()
    assert get_video(video.id).status is S.READY
    assert (team.count("scriptwriter"), team.count("editor")) == (3, 3)


def test_a_revision_changes_only_the_named_segments(make, team: Team) -> None:
    team.answers["editor"] = lambda task: (
        never_pass(task) if task["script_version"] == 1 else {"script_version": 2, "pass": True, "fixes": []}
    )
    script = make().script
    assert script.scenes[0].narration.endswith("Changed.")
    assert script.scenes[1].narration == "One of them stops when it swims."


def test_the_fact_checker_never_changes_the_script(make, team: Team) -> None:
    before = Draft(title="t", summary="s", segments=[Segment(id=1, text="One.", claim_ids=[])] * 2)
    copy = before.model_copy(deep=True)
    fact_checker.check(before, [], fiction=False)
    assert before == copy
    script = make().script
    assert [s.narration for s in script.scenes] == [
        "An octopus has three hearts.", "One of them stops when it swims.",
    ]  # fmt: skip
    assert not {"segments", "title", "text"} & set(FactReport.model_fields)


def test_each_role_gets_only_its_own_slice(make, team: Team) -> None:
    make()
    tasks = dict(team.calls)
    assert "source_url" not in str(tasks["scriptwriter"])
    assert "excerpt" not in str(tasks["scriptwriter"])
    assert "claims" not in tasks["editor"]
    assert "claims" not in tasks["metadata_writer"]
    assert set(tasks["scene_writer"]) == {"video", "segments", "_system", "_problems"}


def test_a_run_stops_when_the_token_budget_is_used_up(make, team: Team) -> None:
    save_settings(AppSettings(token_budget=20_000))
    team.answers["editor"] = never_pass
    with connect() as conn:
        conn.execute("UPDATE videos SET token_budget = NULL")
    video = make()
    assert (video.status, video.hold) == (S.NEEDS_REVIEW, Hold.CRITIC)  # seven small calls still fit

    with connect() as conn:
        conn.execute("UPDATE usage_log SET tokens_in = 15000 WHERE purpose = 'researcher'")
    actions.rewrite_video(video.id)
    calls = len(team.calls)
    worker.produce_next()
    video = get_video(video.id)
    assert (video.status, video.hold) == (S.NEEDS_REVIEW, Hold.TOKENS)
    assert len(team.calls) == calls
    assert stage(video, "script").problem is Problem.BUDGET
    team.answers["editor"] = lambda task: {"script_version": task["script_version"], "pass": True, "fixes": []}
    actions.raise_tokens(video.id, 100_000)
    worker.produce_next()
    assert get_video(video.id).status is S.READY


def publish_with_sources(video: VideoDetail, topic: str) -> None:
    with connect() as conn:
        conn.execute("UPDATE videos SET status = 'published' WHERE id = ?", (video.id,))
        conn.execute("UPDATE sources SET statement = statement || ? WHERE video_id = ?", (topic, video.id))
        conn.execute("DELETE FROM claims WHERE video_id = ?", (video.id,))
        conn.execute(
            "INSERT INTO claims (video_id, text, status, source_id, note)"
            " SELECT video_id, statement, 'supported', id, '' FROM sources WHERE video_id = ?",
            (video.id,),
        )


def test_a_short_with_approved_sources_skips_research(make, team: Team) -> None:
    publish_with_sources(make(), " blue blood copper")
    video = make(Format.SHORT, "Blue blood and copper")
    assert team.count("researcher") == 1
    assert stage(video, "research").status is StageStatus.SKIPPED
    assert len(video.sources) == 3
    assert team.count("fact_checker") == 2


def test_other_formats_and_new_topics_are_always_researched(make, team: Team) -> None:
    publish_with_sources(make(), " blue blood copper")
    make(Format.STANDARD, "Blue blood and copper")
    make(Format.SHORT, "Lighthouse keepers of Norway")
    assert team.count("researcher") == 3


def test_a_retry_starts_at_the_stage_that_failed(make, team: Team) -> None:
    good = team.answers["metadata_writer"]

    def slow(_: object) -> None:
        raise TimedOut("slow")

    team.answers["metadata_writer"] = slow
    video = make()
    assert video.status is S.FAILED
    assert stage(video, "metadata").problem is Problem.TIMEOUT
    assert "retry" in stage(video, "metadata").note
    team.answers["metadata_writer"] = good
    actions.retry_video(video.id, include_unverified=False)
    worker.produce_next()
    assert get_video(video.id).status is S.READY
    assert [team.count(r) for r in ("researcher", "scriptwriter", "fact_checker", "editor", "scene_writer")] == [
        1
    ] * 5


def test_every_call_writes_one_row_with_tokens_and_cost(make, team: Team) -> None:
    video = make()
    rows = log()
    assert [r["purpose"] for r in rows] == [role for role, _ in team.calls]
    expected = {"tokens_in": 1000, "tokens_out": 100, "cost_usd": 0.01, "status": "ok"}
    assert all(expected.items() <= r.items() for r in rows)
    assert all(r["video_id"] == video.id and r["model"] for r in rows)
    assert stage(video, "research").tokens == 1100
    assert video.cost.tokens == 1100 * len(rows)


def test_post_text_cannot_bring_in_a_new_number(make, team: Team) -> None:
    good = team.answers["metadata_writer"](None)
    team.answers["metadata_writer"] = lambda _: good | {"description": "It has 9 brains"}
    assert "not in the script: 9" in make().error


def test_numbers_are_compared_by_value() -> None:
    assert foreign_numbers("3 hearts, 1,200 eggs", "three hearts and 1200 eggs") == []
    assert foreign_numbers("3 PUSO", "May tatlong puso") == []
    assert foreign_numbers("in 1984", "in 1948") == ["1984"]


def test_a_new_number_on_screen_is_left_out(team: Team) -> None:
    team.answers["scene_writer"] = lambda _: {
        "shots": [{"segment_id": 1, "on_screen_text": "5 hearts", "search_query": "octopus", "picture": ""}]
    }
    draft = Draft.model_construct(title="t", segments=[Segment(id=1, text="Three hearts", claim_ids=[])])
    assert scene_writer.plan_shots(draft, styles()["nature_epic"], None)[0].on_screen_text == ""


def test_the_scout_asks_the_model_only_about_close_calls(team: Team) -> None:
    style = styles()["nature_epic"]
    scout.pick_topics("Why volcanoes glow", 1, style, ["Octopus hearts beat"])
    assert team.calls == []
    with pytest.raises(StepFailed, match="Too close"):
        scout.pick_topics("Octopus hearts", 1, style, ["Why the octopus has three hearts"])
    assert team.calls == []
    team.answers["scout"] = lambda _: {"repeats": True}
    with pytest.raises(StepFailed, match="Too close"):
        scout.pick_topics("Octopus blood", 1, style, ["Octopus hearts"])
    assert team.count("scout") == 1


def test_the_scout_fills_a_batch_without_repeats(team: Team) -> None:
    names = ["Octopus hearts", "Octopus hearts explained", "Volcano glass", "Desert frogs", "Glacier mice"]
    team.answers["scout"] = lambda _: {"candidates": [{"topic": t, "angle": "a"} for t in names]}
    picks = scout.pick_topics(None, 3, styles()["nature_epic"], [])
    assert [p.topic for p in picks] == ["Octopus hearts", "Volcano glass", "Desert frogs"]


def test_every_role_has_a_ceiling_and_a_prompt() -> None:
    for role in Role:
        config = role_config(role)
        assert config.max_tokens
        assert role_prompt(role, config.prompt)


def test_every_page_of_numbers_can_be_read(make, team: Team, owner: TestClient) -> None:
    video = make()
    for path in (
        "system",
        "system/formats",
        "costs",
        "channel",
        "series",
        "voices",
        "music",
        f"videos/{video.id}",
    ):
        assert owner.get(f"/api/{path}").status_code == 200, path
    assert owner.get("/api/system").json()["claude_tokens_7d"] == 7 * 1100 - 1100


def test_a_verdict_must_name_a_real_segment(make, team: Team) -> None:
    result = {"segment_id": 99, "statement": "x", "status": "unsupported"}
    team.answers["fact_checker"] = lambda task: {"script_version": task["script_version"], "results": [result]}
    video = make()
    assert (video.status, stage(video, "fact_check").problem) == (S.FAILED, Problem.INVALID_ANSWER)


class FakeModel:
    """Knows two meanings: things about hearts, and everything else."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] if "heart" in t or "pump" in t else [0.0, 1.0] for t in texts]


def test_a_reworded_topic_reaches_the_scout_and_meaning_alone_never_refuses_it(
    team: Team, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.modules.content.meaning.load_model", FakeModel)
    style, earlier = styles()["nature_epic"], ["Octopus hearts explained", "Desert frogs"]
    pick = scout.pick_topics("Three blood pumps in one animal", 1, style, earlier)[0]
    assert team.calls[0][1]["earlier_videos"] == ["Octopus hearts explained"]
    assert pick.dedupe_score == 1.0
    team.answers["scout"] = lambda _: {"repeats": True}
    with pytest.raises(StepFailed, match="Octopus hearts explained"):
        scout.pick_topics("Three blood pumps in one animal", 1, style, earlier)
