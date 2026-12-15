from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from app.modules.content.catalog import Style


class PublicationStatus(StrEnum):
    PENDING = "pending"
    UPLOADING = "uploading"
    PUBLISHED = "published"
    FAILED = "failed"
    # The upload may have gone live before it broke. Never retried without the owner checking first.
    UNVERIFIED = "unverified"


@dataclass(frozen=True)
class PostText:
    """Title, text and tags already fitted to one platform's limits."""

    title: str
    body: str
    tags: list[str]


@dataclass(frozen=True)
class Post:
    """Everything a platform needs to publish one file."""

    file: Path
    thumbnail: Path
    text: PostText
    style: Style
    privacy: str


@dataclass(frozen=True)
class Published:
    remote_id: str
    url: str | None = None
    warning: str | None = None
    ai_label: bool = True  # False when the platform did not take the label and the owner must set it


class PublishUncertain(Exception):
    """The connection broke after the platform had the file, so it may be live."""
