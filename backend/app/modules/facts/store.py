"""Sources and claims of a video. A claim without a stored source keeps the video from rendering."""

import sqlite3

from app.modules.agents.handoffs import FactReport, FoundClaim
from app.modules.content.similarity import overlap
from app.modules.facts.schemas import Claim, ClaimStatus, Source
from app.shared.clock import now_iso
from app.shared.db import connect, transaction
from app.shared.errors import NotFound, RuleViolation

OPEN = (ClaimStatus.UNSUPPORTED, ClaimStatus.CONTRADICTED)
COVERED = 0.6  # share of the topic's words a known source must contain
ENOUGH_SOURCES = 3


def save_found(video_id: int, found: list[FoundClaim]) -> None:
    with transaction() as conn:
        for claim in found:
            _add_source(
                conn, video_id, claim.source_url, claim.source_title, claim.text, claim.excerpt,
                claim.published_at, "research",
            )  # fmt: skip


def approved_sources(video_id: int, topic: str) -> list[Source]:
    """Sources behind checked claims of videos the owner already let out, when they cover this topic."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT DISTINCT s.* FROM sources s JOIN claims c ON c.source_id = s.id"
            " JOIN videos v ON v.id = s.video_id"
            " WHERE v.status IN ('published', 'partial', 'scheduled') AND v.id != ? AND c.status = 'supported'"
            " AND s.excerpt != '' ORDER BY s.id DESC",
            (video_id,),
        ).fetchall()
    fitting = [_source(r) for r in rows if overlap(topic, f"{r['title']} {r['statement']}") >= COVERED]
    unique = {s.statement: s for s in fitting}
    return list(unique.values()) if len(unique) >= ENOUGH_SOURCES else []


def copy_sources(video_id: int, known: list[Source]) -> None:
    with transaction() as conn:
        for s in known:
            _add_source(conn, video_id, s.url, s.title, s.statement, s.excerpt, s.published_at, "earlier video")


def save_report(video_id: int, report: FactReport) -> list[Claim]:
    """Support is decided here, not by the model: it must point at a source that is really stored."""
    stored = {s.id for s in sources(video_id)}
    with transaction() as conn:
        conn.execute("DELETE FROM claims WHERE video_id = ? AND status != ?", (video_id, ClaimStatus.DROPPED))
        for r in report.results:
            source_id = r.claim_id if r.claim_id in stored else None
            status: ClaimStatus = r.status
            if status is ClaimStatus.SUPPORTED and source_id is None:
                status = ClaimStatus.UNSUPPORTED
            conn.execute(
                "INSERT INTO claims (video_id, text, status, source_id, segment_id, note)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (video_id, r.statement, status, source_id, r.segment_id, r.note),
            )
    return open_claims(video_id)


def add_owner_source(conn: sqlite3.Connection, video_id: int, claim_id: int, url: str) -> None:
    claim = conn.execute("SELECT * FROM claims WHERE id = ? AND video_id = ?", (claim_id, video_id)).fetchone()
    if claim is None:
        raise NotFound("Claim not found")
    if claim["status"] == ClaimStatus.CONTRADICTED:
        raise RuleViolation("A source contradicts this claim. Rewrite the script without it.")
    if claim["status"] != ClaimStatus.UNSUPPORTED:
        raise RuleViolation("This claim already has a source")
    source_id = _add_source(conn, video_id, url, url, claim["text"], "", None, "owner")
    conn.execute(
        "UPDATE claims SET status = ?, source_id = ? WHERE id = ?", (ClaimStatus.SUPPORTED, source_id, claim_id)
    )


def drop_open(conn: sqlite3.Connection, video_id: int) -> None:
    """The next script is told to leave these out."""
    conn.execute(
        "UPDATE claims SET status = ? WHERE video_id = ? AND status IN (?, ?)",
        (ClaimStatus.DROPPED, video_id, *OPEN),
    )
    conn.execute("DELETE FROM claims WHERE video_id = ? AND status = ?", (video_id, ClaimStatus.SUPPORTED))


def sources(video_id: int) -> list[Source]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM sources WHERE video_id = ? ORDER BY id", (video_id,))
        return [_source(r) for r in rows]


def used_sources(video_id: int) -> list[Source]:
    """Only the sources a claim in the final script rests on."""
    wanted = {c.source_id for c in claims(video_id) if c.status is ClaimStatus.SUPPORTED}
    return [s for s in sources(video_id) if s.id in wanted]


def claims(video_id: int) -> list[Claim]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM claims WHERE video_id = ? ORDER BY id", (video_id,))
        return [Claim(**{k: r[k] for k in Claim.model_fields}) for r in rows]


def open_claims(video_id: int) -> list[Claim]:
    return [c for c in claims(video_id) if c.status in OPEN]


def dropped(video_id: int) -> list[str]:
    return [c.text for c in claims(video_id) if c.status is ClaimStatus.DROPPED]


def _source(row: sqlite3.Row) -> Source:
    return Source(**{k: row[k] for k in Source.model_fields})


def _add_source(
    conn: sqlite3.Connection, video_id: int, url: str, title: str, statement: str, excerpt: str,
    published_at: str | None, added_by: str,
) -> int:  # fmt: skip
    cursor = conn.execute(
        "INSERT INTO sources (video_id, url, title, statement, excerpt, published_at, added_by, at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (video_id, url, title, statement, excerpt, published_at, added_by, now_iso()),
    )
    return int(cursor.lastrowid or 0)
