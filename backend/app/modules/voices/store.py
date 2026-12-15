"""Recorded voices. Samples and consent records are encrypted, and every step is written to an audit trail."""

import shutil
import sqlite3
from pathlib import Path

from app.modules.connections.vault import seal
from app.modules.voices.schemas import AuditLine, FileKind, Voice, VoiceForm, VoiceOwner, Voices
from app.shared.clock import now_iso
from app.shared.config import get_config
from app.shared.db import connect, transaction
from app.shared.errors import NotFound, RuleViolation

MAX_BYTES = 30 * 1024**2
AUDIO_STARTS = (b"RIFF", b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2", b"OggS", b"fLaC")
CONSENT_STARTS = (b"%PDF", b"\xff\xd8\xff", b"\x89PNG")


def cloning_block(owner: VoiceOwner, has_sample: bool, has_consent: bool) -> str | None:
    """The rule: no clone without a recording, and none of another person without their signed consent."""
    if owner is VoiceOwner.SOMEONE_ELSE and not has_consent:
        return "Add this person's signed consent first"
    if not has_sample:
        return "Add a recording first"
    return None


def list_voices() -> Voices:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM voices ORDER BY id").fetchall()
        audit = conn.execute(
            "SELECT voice_name, action, at FROM voice_audit ORDER BY id DESC LIMIT 100"
        ).fetchall()
    return Voices(voices=[_voice(r) for r in rows], audit=[AuditLine(**dict(a)) for a in audit])


def add_voice(form: VoiceForm) -> int:
    with transaction() as conn:
        cursor = conn.execute(
            "INSERT INTO voices (name, owner, created_at) VALUES (?, ?, ?)", (form.name, form.owner, now_iso())
        )
        voice_id = int(cursor.lastrowid or 0)
        _audit(conn, voice_id, form.name, "created")
    return voice_id


def save_file(voice_id: int, kind: FileKind, data: bytes) -> None:
    if len(data) > MAX_BYTES:
        raise RuleViolation("The file is larger than 30 MB")
    wanted = AUDIO_STARTS if kind is FileKind.SAMPLE else CONSENT_STARTS
    # MP4 audio (m4a) names its type after a 4-byte length.
    is_m4a = kind is FileKind.SAMPLE and data[4:8] == b"ftyp"
    if not data.startswith(wanted) and not is_m4a:
        raise RuleViolation(
            "Use an MP3, WAV, M4A, OGG or FLAC recording" if kind is FileKind.SAMPLE else "Use a PDF, JPG or PNG"
        )
    with transaction() as conn:
        voice = _get(conn, voice_id)
        folder = _folder(voice_id)
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = folder / kind
        path.write_bytes(seal(data))
        path.chmod(0o600)
        column = "has_sample" if kind is FileKind.SAMPLE else "has_consent"
        conn.execute(f"UPDATE voices SET {column} = 1 WHERE id = ?", (voice_id,))  # noqa: S608  fixed names only
        _audit(conn, voice_id, voice["name"], f"{kind} uploaded")


def start_clone(voice_id: int) -> None:
    with transaction() as conn:
        voice = _voice(_get(conn, voice_id))
        _audit(
            conn, voice_id, voice.name, f"clone refused: {voice.blocked}" if voice.blocked else "clone requested"
        )
    if voice.blocked:
        raise RuleViolation(voice.blocked)
    raise RuleViolation("This voice is cleared for cloning, but no cloning service is set up in this studio yet")


def delete_voice(voice_id: int) -> None:
    with transaction() as conn:
        voice = _get(conn, voice_id)
        conn.execute("DELETE FROM voices WHERE id = ?", (voice_id,))
        if _folder(voice_id).exists():
            shutil.rmtree(_folder(voice_id))  # an error here keeps the record, so the trail never lies
        _audit(conn, voice_id, voice["name"], "deleted with its files")


def _voice(row: sqlite3.Row) -> Voice:
    owner, sample, consent = VoiceOwner(row["owner"]), bool(row["has_sample"]), bool(row["has_consent"])
    blocked = cloning_block(owner, sample, consent)
    return Voice(
        id=row["id"], name=row["name"], owner=owner, has_sample=sample, has_consent=consent, blocked=blocked
    )


def _get(conn: sqlite3.Connection, voice_id: int) -> sqlite3.Row:
    row: sqlite3.Row | None = conn.execute("SELECT * FROM voices WHERE id = ?", (voice_id,)).fetchone()
    if row is None:
        raise NotFound("Voice not found")
    return row


def _folder(voice_id: int) -> Path:
    return get_config().data_dir / "voices" / str(voice_id)


def _audit(conn: sqlite3.Connection, voice_id: int, name: str, action: str) -> None:
    conn.execute(
        "INSERT INTO voice_audit (voice_id, voice_name, action, at) VALUES (?, ?, ?, ?)",
        (voice_id, name, action, now_iso()),
    )
