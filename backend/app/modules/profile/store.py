from app.modules.profile.schemas import Profile, ProfileForm
from app.shared.clock import now
from app.shared.db import connect
from app.shared.errors import NotFound, RuleViolation

MAX_PHOTO_BYTES = 2_000_000


def load_profile() -> Profile:
    with connect() as conn:
        row = conn.execute("SELECT body FROM profile").fetchone()
        photo = conn.execute("SELECT updated_at FROM profile_photo").fetchone()
    form = ProfileForm.model_validate_json(row["body"]) if row else ProfileForm()
    return Profile(**form.model_dump(), photo_version=photo["updated_at"] if photo else None)


def save_profile(form: ProfileForm) -> None:
    with connect() as conn:
        conn.execute("INSERT OR REPLACE INTO profile VALUES (1, ?)", (form.model_dump_json(),))


def save_photo(image: bytes) -> None:
    if len(image) > MAX_PHOTO_BYTES:
        raise RuleViolation("The photo is larger than 2 MB")
    media_type = _image_type(image)
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO profile_photo VALUES (1, ?, ?, ?)", (media_type, image, now().isoformat())
        )


def delete_photo() -> None:
    with connect() as conn:
        conn.execute("DELETE FROM profile_photo")


def get_photo() -> tuple[bytes, str]:
    with connect() as conn:
        row = conn.execute("SELECT image, media_type FROM profile_photo").fetchone()
    if row is None:
        raise NotFound("No photo")
    return row["image"], row["media_type"]


def _image_type(image: bytes) -> str:
    """Reads the file itself. The type the browser claims could hide an HTML or SVG file."""
    if image.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if image.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if image.startswith(b"RIFF") and image[8:12] == b"WEBP":
        return "image/webp"
    raise RuleViolation("Use a JPG, PNG or WebP photo")
