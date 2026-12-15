from typing import Annotated

from pydantic import BaseModel, StringConstraints

Required = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Optional = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class LicenseForm(BaseModel):
    license: Required
    source: Required
    rights: Required
    author: Optional = ""
    attribution: Optional = ""


class Asset(BaseModel):
    """One thing in a video that someone else made. License fields may be empty here; `require_license` decides."""

    kind: str
    key: str
    source: str = ""
    license: str = ""
    rights: str = ""
    author: str = ""
    attribution: str = ""


class MusicFile(BaseModel):
    file: str
    license: LicenseForm | None
