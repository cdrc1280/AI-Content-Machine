"""The rules that protect the channel: never post twice, never lose a video that did not upload."""

from pathlib import Path
from typing import Any

import pytest
from conftest import Team
from fastapi.testclient import TestClient

from app import worker
from app.modules.facts.schemas import ClaimStatus
from app.modules.notifications.schemas import NoticeKind
from app.modules.notifications.store import list_notices
from app.modules.production.pipeline import Rendered
from app.modules.publishing.schemas import Post, Published, PublishUncertain
from app.modules.publishing.targets import Target
from app.modules.settings.schemas import AppSettings
from app.modules.settings.store import save_settings
from app.modules.videos import actions, production
from app.modules.videos.queries import get_video, video_dir
from app.modules.videos.retention import delete_old_work
from app.modules.videos.schemas import Hold, Mode, NewBatch, VideoStatus
from app.shared.db import connect
from app.shared.errors import RuleViolation, StepFailed

S = VideoStatus


@pytest.fixture
def uploads(monkeypatch: pytest.MonkeyPatch) -> dict[Target, list[Exception | None]]:
    """What each target does on each attempt. Records attempts by consuming the list."""
    plan: dict[Target, list[Exception | None]] = {t: [] for t in Target}
    calls: list[Target] = []

    def fake(target: Target, _: Post) -> Published:
        calls.append(target)
        outcome = plan[target].pop(0) if plan[target] else None
        if outcome:
            raise outcome
        return Published("id", "https://example.test")

    monkeypatch.setattr(worker, "publish", fake)
    plan["calls"] = calls  # type: ignore[index,assignment]
    return plan


@pytest.fixture
def make(monkeypatch: pytest.MonkeyPatch, connected: None, team: Team) -> object:
    save_settings(
        AppSettings(targets=[Target.YOUTUBE, Target.TIKTOK], delete_after_publish=True, review_first_videos=False)
    )

    def render(job: object) -> Rendered:
        job.out_dir.mkdir(parents=True)  # type: ignore[attr-defined]
        (job.out_dir / "landscape.mp4").write_bytes(b"video")  # type: ignore[attr-defined]
        return Rendered()

    monkeypatch.setattr(production, "render", render)

    def _make(mode: Mode) -> int:
        actions.create_batch(NewBatch(prompt="Octopus", style_id="nature_epic", mode=mode))
        assert worker.expand_batch()
        assert worker.produce_next()
        return 1

    return _make


def cancel_then_finish(_: object) -> Rendered:
    actions.cancel_video(1)
    return Rendered()


def publish_all() -> None:
    while worker.publish_next():
        pass


def test_review_mode_never_posts_by_itself(make, uploads) -> None:
    video = make(Mode.REVIEW)
    publish_all()
    assert get_video(video).status is S.READY
    assert uploads["calls"] == []


def test_files_are_deleted_only_after_every_target_is_live(make, uploads) -> None:
    uploads[Target.TIKTOK] = [StepFailed("rejected")]
    video = make(Mode.PUBLISH)
    publish_all()
    assert get_video(video).status is S.PARTIAL
    assert video_dir(video).exists()

    actions.retry_video(video, include_unverified=False)
    publish_all()
    assert get_video(video).status is S.PUBLISHED
    assert not video_dir(video).exists()


def test_retry_skips_targets_that_are_already_live(make, uploads) -> None:
    uploads[Target.TIKTOK] = [StepFailed("rejected")]
    video = make(Mode.PUBLISH)
    publish_all()
    actions.retry_video(video, include_unverified=False)
    publish_all()
    assert uploads["calls"] == [Target.YOUTUBE, Target.TIKTOK, Target.TIKTOK]


def test_an_uncertain_upload_is_not_retried_without_confirmation(make, uploads) -> None:
    uploads[Target.YOUTUBE] = [PublishUncertain("connection lost")]
    video = make(Mode.PUBLISH)
    publish_all()
    with pytest.raises(RuleViolation, match="Check on the platform"):
        actions.retry_video(video, include_unverified=False)
    actions.retry_video(video, include_unverified=True)
    publish_all()
    assert get_video(video).status is S.PUBLISHED


def test_a_crash_during_upload_does_not_post_again(make, uploads, monkeypatch: pytest.MonkeyPatch) -> None:
    video = make(Mode.PUBLISH)

    def crash(*_: object) -> None:
        raise KeyboardInterrupt

    with monkeypatch.context() as m, pytest.raises(KeyboardInterrupt):
        m.setattr(worker, "publish", crash)
        worker.publish_next()
    worker.recover()
    publish_all()
    assert uploads["calls"] == [Target.TIKTOK]
    assert get_video(video).status is S.PARTIAL


def test_a_last_moment_cancel_still_stops_publishing(make, uploads, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(production, "render", cancel_then_finish)
    video = make(Mode.PUBLISH)
    publish_all()
    assert get_video(video).status is S.CANCELLED
    assert uploads["calls"] == []


def test_cancelling_a_scheduled_video_keeps_it(make) -> None:
    video = make(Mode.SCHEDULE)
    actions.cancel_video(video)
    assert get_video(video).status is S.READY
    assert Path(video_dir(video) / "landscape.mp4").exists()


def test_publish_mode_needs_a_connected_platform(owner: TestClient) -> None:
    owner.put("/api/connections/secrets/pexels_api_key", json={"value": "x"})
    body = {"prompt": "x", "style_id": "nature_epic", "mode": "publish"}
    assert owner.post("/api/batches", json=body).status_code == 409


def test_a_batch_holds_at_most_40_videos(owner: TestClient) -> None:
    assert owner.post("/api/batches", json={"count": 41, "style_id": "nature_epic"}).status_code == 422


def test_the_owner_is_told_when_a_video_is_ready(make, uploads) -> None:
    video = make(Mode.REVIEW)
    notice = list_notices(10).items[0]
    assert (notice.kind, notice.video_id, notice.body) == (NoticeKind.READY, video, "Octopus hearts")


def test_the_owner_is_told_which_upload_failed_and_then_that_all_are_live(make, uploads) -> None:
    uploads[Target.TIKTOK] = [StepFailed("rejected")]
    video = make(Mode.PUBLISH)
    publish_all()
    problem = list_notices(10).items[0]
    assert problem.kind is NoticeKind.UPLOAD_PROBLEM
    assert "TikTok: rejected" in problem.body
    actions.retry_video(video, include_unverified=False)
    publish_all()
    assert list_notices(10).items[0].kind is NoticeKind.LIVE


def test_cancelling_sends_no_notice(make, uploads, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(production, "render", cancel_then_finish)
    make(Mode.REVIEW)
    assert list_notices(10).items == []


def doubt(task: dict[str, Any], **result: object) -> dict[str, Any]:
    found = {
        "segment_id": 1,
        "statement": "It has five hearts",
        "status": "unsupported",
        "note": "No page says so",
    }
    cited = [
        {"segment_id": s["id"], "statement": s["text"], "claim_id": c, "status": "supported"}
        for s in task["segments"]
        for c in s["claim_ids"]
    ]
    return {"script_version": task["script_version"], "results": [*cited, found | result]}


def test_an_unsupported_claim_stops_the_video_before_rendering(
    make, team: Team, monkeypatch: pytest.MonkeyPatch
) -> None:
    team.answers["fact_checker"] = doubt
    monkeypatch.setattr(production, "render", lambda _: pytest.fail("rendered an unchecked script"))
    video = get_video(make(Mode.PUBLISH))
    assert (video.status, video.hold) == (S.NEEDS_REVIEW, Hold.CLAIMS)
    assert [c.text for c in video.claims if c.status is ClaimStatus.UNSUPPORTED] == ["It has five hearts"]
    with pytest.raises(RuleViolation):
        actions.publish_video(video.id)


def test_a_source_from_the_owner_lets_the_video_go_on(make, team: Team) -> None:
    team.answers["fact_checker"] = doubt
    video = get_video(make(Mode.REVIEW))
    claim = next(c for c in video.claims if c.status is ClaimStatus.UNSUPPORTED)
    actions.add_claim_source(video.id, claim.id, "https://example.org/five")
    done = team.count("fact_checker")
    assert worker.produce_next()
    assert get_video(video.id).status is S.READY
    assert team.count("fact_checker") == done


def test_a_contradicted_claim_cannot_be_waved_through(make, team: Team) -> None:
    team.answers["fact_checker"] = lambda task: doubt(task, claim_id=1, status="contradicted")
    video = get_video(make(Mode.REVIEW))
    claim = next(c for c in video.claims if c.status is ClaimStatus.CONTRADICTED)
    with pytest.raises(RuleViolation, match="contradicts"):
        actions.add_claim_source(video.id, claim.id, "https://example.org/five")


def test_a_claim_that_is_not_stored_does_not_count(make, team: Team) -> None:
    team.answers["fact_checker"] = lambda task: doubt(task, claim_id=99, status="supported")
    assert get_video(make(Mode.REVIEW)).hold is Hold.CLAIMS


def test_a_rewrite_is_told_what_to_leave_out(make, team: Team) -> None:
    team.answers["fact_checker"] = doubt
    video = make(Mode.REVIEW)
    actions.rewrite_video(video)
    assert worker.produce_next()
    again = [task for role, task in team.calls if role == "scriptwriter" and "fixes" not in task][-1]
    assert again["do_not_say"] == ["It has five hearts"]
    assert team.count("researcher") == 1


def test_a_render_over_the_budget_cap_is_blocked_until_the_owner_raises_it(
    make, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(production, "estimate", lambda *_: 6.0)
    video = get_video(make(Mode.REVIEW))
    assert (video.status, video.hold, video.has_files) == (S.NEEDS_REVIEW, Hold.BUDGET, False)
    actions.raise_budget(video.id, 5.99)
    worker.produce_next()
    assert get_video(video.id).hold is Hold.BUDGET
    actions.raise_budget(video.id, 6)
    worker.produce_next()
    assert get_video(video.id).status is S.READY


@pytest.mark.parametrize("mode", [Mode.PUBLISH, Mode.SCHEDULE])
def test_the_first_five_videos_wait_for_the_owner(make, uploads, mode: Mode) -> None:
    save_settings(AppSettings(targets=[Target.YOUTUBE]))
    video = make(mode)
    publish_all()
    assert get_video(video).status is S.READY
    assert uploads["calls"] == []
    with connect() as conn:
        conn.executemany(
            "INSERT INTO videos (topic, style_id, duration, mode, status, created_at, updated_at)"
            " VALUES (?, 'nature_epic', 60, 'review', 'published', '', '')",
            [(f"old {n}",) for n in range(5)],
        )
        assert not actions.must_review(conn)


def test_a_topic_the_channel_already_covered_is_refused(make) -> None:
    make(Mode.REVIEW)
    actions.create_batch(NewBatch(prompt="The octopus and its hearts", style_id="nature_epic"))
    assert worker.expand_batch()
    with connect() as conn:
        batch = conn.execute("SELECT * FROM batches ORDER BY id DESC").fetchone()
    assert batch["status"] == "failed"
    assert "Octopus hearts" in batch["error"]


def test_a_short_goes_only_to_vertical_targets(make, uploads) -> None:
    make(Mode.REVIEW)
    with connect() as conn:
        conn.execute("UPDATE videos SET format = 'short'")
    actions.publish_video(1)
    publish_all()
    assert uploads["calls"] == [Target.TIKTOK]


def test_the_stored_ai_record_follows_every_upload(make, uploads) -> None:
    video = make(Mode.PUBLISH)
    publish_all()
    detail = get_video(video)
    assert detail.ai_use
    assert detail.ai_use.voice.startswith("Edge TTS")
    assert all(p.ai_label for p in detail.publications)


def test_old_work_goes_but_finished_files_stay(make) -> None:
    save_settings(AppSettings(keep_work_days=7))
    video = make(Mode.REVIEW)
    work = video_dir(video) / "work"
    work.mkdir()
    assert delete_old_work() == 0
    with connect() as conn:
        conn.execute("UPDATE videos SET updated_at = '2020-01-01T00:00:00+00:00'")
    assert delete_old_work() == 1
    assert (video_dir(video) / "landscape.mp4").exists()


def test_a_live_post_without_the_ai_label_needs_the_owner() -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO videos (id, topic, style_id, duration, mode, status, created_at, updated_at)"
            " VALUES (900, 'Hearts', 'nature_epic', 60, 'review', 'publishing', 't', 't')"
        )
        conn.execute(
            "INSERT INTO publications (video_id, target, status, url, ai_label, updated_at)"
            " VALUES (900, 'facebook', 'published', 'https://fb.test/1', 0, 't')"
        )
    worker._settle(900)
    notice = list_notices(10).items[0]
    assert notice.kind is NoticeKind.UPLOAD_PROBLEM
    assert "no AI label" in notice.body
