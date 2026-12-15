from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, StringConstraints


class VoiceOwner(StrEnum):
    ME = "me"
    SOMEONE_ELSE = "someone_else"


class FileKind(StrEnum):
    SAMPLE = "sample"
    CONSENT = "consent"


class VoiceForm(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    owner: VoiceOwner


class AuditLine(BaseModel):
    voice_name: str
    action: str
    at: str


class Voice(VoiceForm):
    id: int
    has_sample: bool
    has_consent: bool
    blocked: str | None  # why it cannot be cloned yet


class Voices(BaseModel):
    voices: list[Voice]
    audit: list[AuditLine]
