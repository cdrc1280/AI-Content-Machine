"""Encrypted storage for what platforms issue at sign-in. Keys the owner sets live in .env (keys.py).

The key file sits next to the database, readable only by the app.
"""

import os
from enum import StrEnum

from cryptography.fernet import Fernet, InvalidToken

from app.shared.clock import now_iso
from app.shared.config import get_config
from app.shared.db import connect
from app.shared.errors import StepFailed


class Secret(StrEnum):
    YOUTUBE_REFRESH_TOKEN = "youtube_refresh_token"
    FACEBOOK_PAGE_ID = "facebook_page_id"
    FACEBOOK_PAGE_TOKEN = "facebook_page_token"
    TIKTOK_REFRESH_TOKEN = "tiktok_refresh_token"
    TELEGRAM_CHAT_ID = "telegram_chat_id"


def _fernet() -> Fernet:
    path = get_config().data_dir / "vault.key"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(Fernet.generate_key())
    except FileExistsError:
        pass
    return Fernet(path.read_bytes())


def save_secret(name: Secret, value: str) -> None:
    token = _fernet().encrypt(value.strip().encode()).decode()
    with connect() as conn:
        conn.execute("INSERT OR REPLACE INTO secrets VALUES (?, ?, ?)", (name, token, now_iso()))


def delete_secret(name: Secret) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM secrets WHERE name = ?", (name,))


def get_secret(name: Secret) -> str | None:
    with connect() as conn:
        row = conn.execute("SELECT ciphertext FROM secrets WHERE name = ?", (name,)).fetchone()
    if row is None:
        return None
    try:
        return _fernet().decrypt(row["ciphertext"].encode()).decode()
    except InvalidToken as e:
        raise StepFailed(f"{name} cannot be decrypted: vault.key was replaced. Connect again.") from e


def require_secret(name: Secret) -> str:
    value = get_secret(name)
    if not value:
        raise StepFailed(f"Missing {name.replace('_', ' ')}. Connect again on the Connections page.")
    return value


def saved_secrets() -> set[str]:
    with connect() as conn:
        return {row["name"] for row in conn.execute("SELECT name FROM secrets")}


def seal(data: bytes) -> bytes:
    """For files that must not be readable on disk, such as voice samples."""
    return _fernet().encrypt(data)


def unseal(data: bytes) -> bytes:
    return _fernet().decrypt(data)
