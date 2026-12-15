"""The context that stays the same for every video of a channel, a series or a style."""

from app.modules.content.catalog import Style
from app.modules.looks.schemas import ArtStyleForm
from app.modules.profile.store import load_profile


def channel() -> str:
    """The owner's channel details. Their name, contact details and links never leave the studio."""
    profile = load_profile()
    details = {
        "Channel name": profile.channel_name,
        "Focus": profile.niche,
        "Audience": profile.audience,
        "Tone": profile.tone,
    }
    lines = "\n".join(f"- {label}: {value}" for label, value in details.items() if value)
    return f"Fit this channel without bending the facts or the rules:\n{lines}" if lines else ""


def mood(style: Style) -> str:
    return f"Look of the video: {style.name} ({style.description})"


def drawing_style(style: ArtStyleForm | None) -> str:
    if style is None:
        return "The pictures are stock footage. Leave picture empty."
    return (
        f"The pictures are drawn. Technique: {style.technique}. Lighting: {style.lighting}. "
        f"Framing: {style.framing}. Background: {style.background}."
    )


def joined(*parts: str) -> str:
    return "\n\n".join(p for p in parts if p)
