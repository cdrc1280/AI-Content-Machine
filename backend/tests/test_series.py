from typing import Any

import pytest
from conftest import Team

from app import worker
from app.modules.agents.handoffs import Draft, Segment, Track
from app.modules.content.schemas import EpisodeNotes
from app.modules.production.pipeline import Rendered
from app.modules.series import planner, store
from app.modules.series.cliffhanger import cliffhanger_problems
from app.modules.series.schemas import Bible, EpisodePlan, MakeEpisodes, NewSeries, SeasonPlan
from app.modules.series.story import story_for
from app.modules.videos import production
from app.modules.videos.queries import get_video
from app.modules.videos.schemas import VideoStatus
from app.shared.errors import RuleViolation

HOOK = "But who lit the lamp?"
BIBLE = Bible(narrator="A calm keeper", characters=["Mara, red coat"], arc="From doubt to proof")


def lines(first: str, last: str, track: Track) -> list[Segment]:
    return [Segment(id=n, text=t, claim_ids=[], track=track) for n, t in enumerate((first, last), 1)]


def episode(first: str, last: str, **notes: object) -> Draft:
    filled = {"summary": "Mara climbs.", "open_threads": ["who lit the lamp"], "cliffhanger": HOOK, **notes}
    return Draft(
        title="Lamp",
        summary="A lamp",
        segments=[*lines(first, last, Track.MAIN), *lines(first, last, Track.SHORT)],
        episode=EpisodeNotes.model_validate(filled),
    )


def test_an_episode_before_the_finale_must_end_on_its_cliffhanger() -> None:
    good = episode("Night falls.", f"The stairs are dark. {HOOK.upper()}")
    assert cliffhanger_problems(good, finale=False, last_hook="") == []
    after = episode("Night falls.", f"{HOOK} Follow for more.")
    assert "nothing after it" in cliffhanger_problems(after, finale=False, last_hook="")[0]
    empty = episode("Night falls.", "The end.", cliffhanger="")
    assert "must end on one" in cliffhanger_problems(empty, finale=False, last_hook="")[0]
    assert cliffhanger_problems(good.model_copy(update={"episode": None}), finale=False, last_hook="")


def test_both_formats_need_the_cliffhanger() -> None:
    whole = episode("Night falls.", HOOK)
    half = whole.model_copy(update={"segments": [*whole.track(Track.MAIN), *lines("a", "b", Track.SHORT)]})
    assert cliffhanger_problems(half, finale=False, last_hook="")


def test_the_finale_resolves_instead() -> None:
    assert cliffhanger_problems(episode("a", HOOK), finale=True, last_hook="")
    closed = episode("a", "It was Mara.", cliffhanger="", open_threads=[])
    assert cliffhanger_problems(closed, finale=True, last_hook="") == []


def test_the_next_episode_must_pick_up_the_last_hook() -> None:
    ignores = episode("Another day.", HOOK)
    assert "picks_up" in cliffhanger_problems(ignores, finale=False, last_hook="Who?")[0]
    answers = episode("The lamp was lit by no one.", HOOK, picks_up="lit by no one")
    assert cliffhanger_problems(answers, finale=False, last_hook="Who?") == []


@pytest.fixture
def season(monkeypatch: pytest.MonkeyPatch, connected: None) -> int:
    plans = [EpisodePlan(title=f"E{n}", outline="Climbs", hook=HOOK if n < 3 else "") for n in (1, 2, 3)]
    monkeypatch.setattr(planner, "ask_claude", lambda *_, **__: SeasonPlan(bible=BIBLE, episodes=plans))
    new = NewSeries(name="Lamp", premise="A lamp", fiction=True, episode_count=3, style_id="nature_epic")
    series_id = store.add_series(new)
    assert planner.plan_next()
    return series_id


def test_a_season_plan_needs_every_episode_and_hook() -> None:
    one = EpisodePlan(title="a", outline="b", hook="")
    assert "exactly 3" in planner.season_problems(SeasonPlan(bible=BIBLE, episodes=[one]), 3)[0]
    assert "need a hook" in planner.season_problems(SeasonPlan(bible=BIBLE, episodes=[one, one]), 2)[0]


def test_each_episode_is_told_what_came_before(season: int, team: Team, monkeypatch: pytest.MonkeyPatch) -> None:
    def write(task: dict[str, Any]) -> dict[str, Any]:
        picks_up = {"picks_up": "a"} if "The last episode ended" in task["episode"] else {}
        return episode("a", HOOK, **picks_up).model_dump(mode="json", exclude={"version"})

    team.answers["scriptwriter"] = write
    team.answers["researcher"] = lambda _: pytest.fail("fiction needs no research")
    monkeypatch.setattr(production, "render", lambda _: Rendered())
    store.make_episodes(season, MakeEpisodes(count=2))
    while worker.produce_next():
        pass
    tasks = [task for role, task in team.calls if role == "scriptwriter"]
    briefs = [task["episode"] for task in tasks]
    assert "From doubt to proof" in tasks[0]["_system"]
    assert tasks[0]["_system"] == tasks[1]["_system"]  # the same start, so it can be cached for the season
    assert "Mara climbs." not in briefs[0]
    assert "Mara climbs." in briefs[1]
    assert HOOK in briefs[1]
    assert "who lit the lamp" in briefs[1]
    detail = store.get_series(season)
    assert [e.video_status for e in detail.episodes] == [VideoStatus.READY, VideoStatus.READY, None]
    assert get_video(1).episode_of is not None
    with pytest.raises(RuleViolation):
        store.save_episode(season, 1, EpisodePlan(title="x", outline="y", hook="z"))


def test_an_episode_waits_for_the_one_before_it(season: int) -> None:
    with pytest.raises(Exception, match="Episode 1 has no script"):
        story_for(store_episode_id(2))


def store_episode_id(number: int) -> int:
    with store.connect() as conn:
        return int(conn.execute("SELECT id FROM episodes WHERE number = ?", (number,)).fetchone()[0])


def test_every_episode_before_the_finale_keeps_a_hook(season: int) -> None:
    with pytest.raises(RuleViolation, match="needs a hook"):
        store.save_episode(season, 2, EpisodePlan(title="x", outline="y", hook=" "))
    store.save_episode(season, 3, EpisodePlan(title="x", outline="y", hook=""))
