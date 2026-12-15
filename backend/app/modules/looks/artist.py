"""Pictures for a video. `Artist` is the seam: another image generator only has to offer the same two methods."""

from typing import Protocol

from pydantic import BaseModel, Field

from app.modules.content.claude import ask_claude
from app.modules.content.schemas import Scene
from app.modules.looks.schemas import ArtStyleForm, AvatarForm
from app.modules.looks.svg import BadDrawing, clean, without

AVATAR_SIZE = (800, 900)
PREVIEW_SIZE = (1280, 720)

ILLUSTRATOR = """You are an illustrator who draws finished scenes as SVG. Compose like a picture book spread: one
clear subject, real depth with foreground, middle and background, overlapping shapes, considered proportions, 60 to
200 elements. Build figures from smooth paths, not stacked primitives. Follow the given traits and palette exactly;
tints and shades of the palette are fine. Never draw a real person, a brand, a logo or an existing character, and
never copy an artist's or studio's signature look. No text or letters. Only shapes, gradients, masks and filters:
no images, scripts, fonts or outside links. Answer with a complete, valid <svg>."""


class Artist(Protocol):
    def scene(self, scene: Scene, style: ArtStyleForm, size: tuple[int, int], cast: str) -> str: ...
    def avatar(self, avatar: AvatarForm, style: ArtStyleForm) -> str: ...


class Picture(BaseModel):
    svg: str = Field(min_length=1, description="The complete SVG document")


class ClaudeArtist:
    """Draws vector art on the owner's Claude plan. It cannot make photos or painted textures."""

    def scene(self, scene: Scene, style: ArtStyleForm, size: tuple[int, int], cast: str) -> str:
        width, height = size
        recurring = f"Recurring characters, always drawn the same way: {cast}\n" if cast else ""
        return _draw(
            f"{_traits(style)}{recurring}Draw what this moment is about: {scene.narration}\n"
            f'Picture: {scene.picture or scene.search_query}\nviewBox must be "0 0 {width} {height}".'
            " Fill the whole frame."
            " Keep the lowest quarter calm, because captions sit there.",
            size,
        )

    def avatar(self, avatar: AvatarForm, style: ArtStyleForm) -> str:
        width, height = AVATAR_SIZE
        picture = _draw(
            f"{_traits(style)}Draw an invented narrator, head and shoulders, facing the viewer.\n"
            f"Appearance: {avatar.appearance}\nHair: {avatar.hair}\nOutfit: {avatar.outfit}\n"
            f"Age: {avatar.age_range}\nBehind them: {avatar.background}, as one simple rounded shape.\n"
            f'viewBox must be "0 0 {width} {height}". Transparent outside the figure and that shape.\n'
            'Draw the mouth twice in the same place: <g id="mouth-closed"> and <g id="mouth-open">.',
            AVATAR_SIZE,
            groups=("mouth-closed", "mouth-open"),
        )
        return picture


def _draw(prompt: str, size: tuple[int, int], groups: tuple[str, ...] = ()) -> str:
    def problems(picture: Picture) -> list[str]:
        try:
            drawing = clean(picture.svg, *size)
            for group in groups:
                without(drawing, group)
        except BadDrawing as e:
            return [str(e)]
        return []

    return clean(ask_claude(ILLUSTRATOR, prompt, Picture, purpose="drawing", rule=problems).svg, *size)


def _traits(style: ArtStyleForm) -> str:
    return (
        f"Technique: {style.technique}\nPalette: {', '.join(style.palette)}\nLine weight: {style.line_weight}\n"
        f"Lighting: {style.lighting}\nFraming: {style.framing}\nBackground: {style.background}\n"
    )
