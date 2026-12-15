from enum import StrEnum
from typing import Annotated
from urllib.parse import urlparse

from pydantic import AfterValidator, BaseModel, StringConstraints


def _web_address(value: str) -> str:
    url = urlparse(value)
    if url.scheme not in ("http", "https") or "." not in url.netloc or any(c.isspace() for c in value):
        raise ValueError("Enter a full web address, such as https://example.org/page")
    return value


WebAddress = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=1000), AfterValidator(_web_address)
]


class ClaimStatus(StrEnum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    CONTRADICTED = "contradicted"  # a source says something else
    DROPPED = "dropped"  # the next script must leave it out


class Source(BaseModel):
    id: int
    url: str
    title: str
    statement: str
    excerpt: str  # the words of the page; empty when the owner vouched for it
    published_at: str | None
    added_by: str


class Claim(BaseModel):
    id: int
    text: str
    status: ClaimStatus
    source_id: int | None
    segment_id: int | None
    note: str


class SourceForm(BaseModel):
    url: WebAddress
