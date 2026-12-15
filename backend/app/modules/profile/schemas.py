import re
from typing import Annotated
from urllib.parse import urlparse

from pydantic import AfterValidator, BaseModel, StringConstraints


def _email(value: str) -> str:
    if value and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise ValueError("Enter a full email address")
    return value


def _link(value: str) -> str:
    """Links are shown as clickable, so only web addresses are allowed."""
    if not value:
        return value
    if "://" not in value:
        value = f"https://{value}"
    url = urlparse(value)
    if url.scheme not in ("http", "https") or "." not in url.netloc or " " in value:
        raise ValueError("Enter a full web address, such as https://youtube.com/@yourchannel")
    return value


Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=600)]
Email = Annotated[Line, AfterValidator(_email)]
Link = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300), AfterValidator(_link)]


class ProfileForm(BaseModel):
    name: Line = ""
    email: Email = ""
    phone: Line = ""
    location: Line = ""
    bio: Text = ""
    # Claude sees only these four (content/writer.py).
    channel_name: Line = ""
    niche: Line = ""
    audience: Line = ""
    tone: Line = ""
    website: Link = ""
    youtube: Link = ""
    facebook: Link = ""
    tiktok: Link = ""
    instagram: Link = ""


class Profile(ProfileForm):
    photo_version: str | None = None
