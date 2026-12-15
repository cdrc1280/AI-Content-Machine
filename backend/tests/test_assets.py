"""Nothing without a license or a consent record gets into a video, and drawings carry only shapes."""

from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.modules.channel.queries import programs
from app.modules.channel.schemas import ChannelTotals
from app.modules.content.similarity import Covered
from app.modules.licenses.schemas import Asset, LicenseForm
from app.modules.licenses.store import require_license, save_assets, save_music_license
from app.modules.looks import store as looks
from app.modules.looks.schemas import ArtStyleForm, AvatarForm
from app.modules.looks.svg import BadDrawing, clean, without
from app.modules.production.music import pick_music
from app.modules.voices import store as voices
from app.modules.voices.schemas import FileKind, VoiceForm, VoiceOwner
from app.shared.config import get_config
from app.shared.errors import RuleViolation, StepFailed

SHAPES = '<g id="mouth-open"><circle r="4"/></g><g id="mouth-closed"><path d="M0 0"/></g>' + "<rect/>" * 6
DRAWING = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">{SHAPES}</svg>'


@pytest.mark.parametrize("missing", ["license", "source", "rights"])
def test_an_asset_without_a_full_license_is_blocked(missing: str) -> None:
    asset = Asset(kind="music", key="a.mp3", source="https://x.test", license="CC BY 4.0", rights="Commercial use")
    assert require_license(asset) is asset
    with pytest.raises(StepFailed, match="No license"):
        require_license(asset.model_copy(update={missing: "  "}))
    with pytest.raises(StepFailed):
        save_assets(1, [asset.model_copy(update={missing: ""})])


def test_music_is_used_only_once_its_license_is_saved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "music").mkdir()
    (tmp_path / "music" / "calm.mp3").write_bytes(b"ID3")
    monkeypatch.setenv("ACM_MUSIC_DIR", str(tmp_path / "music"))
    get_config.cache_clear()
    assert pick_music("nature_epic") is None
    save_music_license("calm.mp3", LicenseForm(license="CC BY", source="https://x.test", rights="All"))
    track = pick_music("nature_epic")
    assert track
    assert track.path.name == "calm.mp3"


def test_another_persons_voice_needs_their_consent() -> None:
    voice_id = voices.add_voice(VoiceForm(name="Ana", owner=VoiceOwner.SOMEONE_ELSE))
    voices.save_file(voice_id, FileKind.SAMPLE, b"RIFF....secret recording")
    with pytest.raises(RuleViolation, match="consent"):
        voices.start_clone(voice_id)
    voices.save_file(voice_id, FileKind.CONSENT, b"%PDF signed")
    assert voices.list_voices().voices[0].blocked is None
    stored = (get_config().data_dir / "voices" / str(voice_id) / "sample").read_bytes()
    assert b"secret recording" not in stored
    actions = [a.action for a in voices.list_voices().audit]
    refused = "clone refused: Add this person's signed consent first"
    assert actions == ["consent uploaded", refused, "sample uploaded", "created"]


def test_drawings_lose_scripts_and_outside_links() -> None:
    bad = DRAWING.replace(
        "<rect/>",
        '<script>x()</script><image href="http://x.test/a.png"/><foreignObject/>'
        '<rect onclick="x()" fill="url(http://x.test)" href="http://x.test"/><use href="#mouth-open"/>',
        1,
    )
    safe = clean(bad, 10, 10)
    assert not [word for word in ("script", "image", "foreignObject", "onclick", "x.test") if word in safe]
    assert 'href="#mouth-open"' in safe


@pytest.mark.parametrize("bad", ["<svg", DRAWING.replace("0 0 10 10", "0 0 5 5"), "<!DOCTYPE svg>" + DRAWING])
def test_a_broken_drawing_is_refused(bad: str) -> None:
    with pytest.raises(BadDrawing):
        clean(bad, 10, 10)


def test_the_two_mouths_can_be_separated() -> None:
    assert "mouth-open" not in without(DRAWING, "mouth-open")
    with pytest.raises(BadDrawing):
        without(DRAWING, "hat")


STYLE = {
    "name": "Mine", "technique": "Flat shapes", "palette": ["#112233", "#445566", "#778899"],
    "line_weight": "none", "lighting": "soft", "framing": "wide", "background": "plain",
}  # fmt: skip
AVATAR = {
    "name": "Mara", "appearance": "round face", "hair": "short", "outfit": "red coat", "age_range": "adult",
    "background": "window", "voice": "en-US-JennyNeural", "language": "English", "invented": True,
}  # fmt: skip


@pytest.mark.parametrize("text", ["In the style of a famous painter", "Ghibli fields", "like Pixar"])
def test_styles_are_described_by_traits_not_by_someones_signature(text: str) -> None:
    with pytest.raises(ValidationError, match="Describe traits"):
        ArtStyleForm.model_validate({**STYLE, "technique": text})


def test_a_narrator_keeps_its_look_until_the_style_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    class Pencil:
        def scene(self, *_: object) -> str:
            return DRAWING

        def avatar(self, avatar: AvatarForm, _: object) -> str:
            return DRAWING.replace("<rect/>", f'<rect id="{avatar.name}"/>', 1)

    monkeypatch.setattr(looks, "artist", Pencil())
    avatar_id = looks.add_avatar(AvatarForm.model_validate(AVATAR))
    look = looks.draw_avatar(avatar_id, 1)
    assert looks.draw_next()
    looks.change_avatar(avatar_id, AvatarForm.model_validate({**AVATAR, "name": "Other"}))
    assert not looks.draw_next()
    assert 'id="Mara"' in looks.avatar_frames(look)[1]
    looks.change_art_style(1, ArtStyleForm.model_validate(STYLE))
    with pytest.raises(StepFailed, match="not finished"):
        looks.avatar_frames(look)
    assert looks.draw_next()
    assert 'id="Mara"' in looks.avatar_frames(look)[1]


def test_near_duplicates_are_found_by_their_meaningful_words() -> None:
    earlier = ["Why octopuses have three hearts", "The fall of Rome"]
    assert Covered(earlier).duplicate("How the octopus uses its three hearts") == earlier[0]
    assert Covered(earlier).duplicate("Why octopuses have blue blood") is None


def test_youtubes_higher_bar_starts_in_february_2027() -> None:
    totals = {"youtube": ChannelTotals(followers=1000, watch_hours_year=4000, shorts_views_90d=0)}
    ads = {day: programs(totals, day)[1] for day in (date(2027, 1, 31), date(2027, 2, 1))}
    assert [p.reached for p in ads.values()] == [True, False]
