"""Turns the approved script into shots. Timing comes later, from the recorded voice."""

from app.modules.agents.context import drawing_style, joined, mood
from app.modules.agents.handoffs import Draft, Segment, Shot, ShotList, ids
from app.modules.agents.roles import Role
from app.modules.agents.runner import run_agent
from app.modules.content.catalog import Style
from app.modules.content.numbers import foreign_numbers
from app.modules.looks.schemas import ArtStyleForm

PER_CALL = 30  # a film has more segments than one answer can hold


def plan_shots(draft: Draft, style: Style, art: ArtStyleForm | None) -> list[Shot]:
    shots: list[Shot] = []
    for start in range(0, len(draft.segments), PER_CALL):
        shots += _shots(draft.title, draft.segments[start : start + PER_CALL], style, art)
    return shots


def _shots(title: str, segments: list[Segment], style: Style, art: ArtStyleForm | None) -> list[Shot]:
    wanted = ids(segments)

    def problems(found: ShotList) -> list[str]:
        given = [s.segment_id for s in found.shots]
        return [] if len(given) == len(wanted) and set(given) == wanted else ["Give exactly one shot per segment"]

    found = run_agent(
        Role.SCENE_WRITER,
        {"video": title, "segments": [s.model_dump(include={"id", "text"}) for s in segments]},
        ShotList,
        fixed=joined(mood(style), drawing_style(art)),
        rule=problems,
    )
    said = {s.id: s.text for s in segments}
    shots = sorted(found.shots, key=lambda s: s.segment_id)
    # An unchecked number on screen would be a new claim, so that text is left out.
    return [
        s.model_copy(update={"on_screen_text": ""}) if foreign_numbers(s.on_screen_text, said[s.segment_id]) else s
        for s in shots
    ]
