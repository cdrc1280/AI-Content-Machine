"""One owner, one password. There is no default password: the first visit sets it."""

import hashlib
import secrets
import time
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.modules.auth.schemas import Device
from app.shared.clock import now, now_iso
from app.shared.db import connect, transaction
from app.shared.errors import RuleViolation

SESSION_DAYS = 14
MAX_FAILURES = 5
LOCK_SECONDS = 300
SEEN_EVERY = timedelta(minutes=5)

_hasher = PasswordHasher()
_failures: list[float] = []


def needs_setup() -> bool:
    with connect() as conn:
        return conn.execute("SELECT 1 FROM owner").fetchone() is None


def set_first_password(password: str, user_agent: str) -> str:
    hashed = _hasher.hash(password)
    with connect() as conn:
        if not conn.execute("INSERT OR IGNORE INTO owner VALUES (1, ?)", (hashed,)).rowcount:
            raise RuleViolation("A password is already set")
    return _new_session(user_agent)


def login(password: str, user_agent: str) -> str:
    if not _password_ok(password):
        raise RuleViolation("Wrong password")
    return _new_session(user_agent)


def change_password(current: str, new: str, user_agent: str) -> str:
    """Signs out every other session."""
    if not _password_ok(current):
        raise RuleViolation("Current password is wrong")
    with transaction() as conn:
        conn.execute("UPDATE owner SET password_hash = ?", (_hasher.hash(new),))
        conn.execute("DELETE FROM sessions")
    return _new_session(user_agent)


def is_valid(token: str | None) -> bool:
    if not token:
        return False
    with connect() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE token_hash = ?", (_digest(token),)).fetchone()
        if row is None or row["expires_at"] <= now().isoformat():
            return False
        # Pages poll every few seconds, so this is written only now and then.
        if (row["last_seen_at"] or "") < (now() - SEEN_EVERY).isoformat(timespec="seconds"):
            conn.execute("UPDATE sessions SET last_seen_at = ? WHERE token_hash = ?", (now_iso(), _digest(token)))
    return True


def list_devices(token: str | None) -> list[Device]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT rowid, * FROM sessions WHERE expires_at > ? ORDER BY last_seen_at DESC", (now().isoformat(),)
        ).fetchall()
    return [
        Device(
            id=r["rowid"],
            name=_device_name(r["user_agent"]),
            current=r["token_hash"] == _digest(token or ""),
            signed_in_at=r["created_at"],
            last_seen_at=r["last_seen_at"],
        )
        for r in rows
    ]


def sign_out_device(device_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE rowid = ?", (device_id,))


def sign_out_others(token: str | None) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash != ?", (_digest(token or ""),))


def logout(token: str | None) -> None:
    if token:
        with connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_digest(token),))


def _password_ok(password: str) -> bool:
    recent = [t for t in _failures if time.monotonic() - t < LOCK_SECONDS]
    _failures[:] = recent
    if len(recent) >= MAX_FAILURES:
        raise RuleViolation("Too many attempts. Try again in 5 minutes.")
    with connect() as conn:
        row = conn.execute("SELECT password_hash FROM owner").fetchone()
    try:
        if row and _hasher.verify(row["password_hash"], password):
            _failures.clear()
            return True
    except VerifyMismatchError:
        pass
    _failures.append(time.monotonic())
    return False


def _new_session(user_agent: str) -> str:
    token = secrets.token_urlsafe(32)
    expires = (now() + timedelta(days=SESSION_DAYS)).isoformat()
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now().isoformat(),))
        conn.execute(
            "INSERT INTO sessions (token_hash, expires_at, user_agent, created_at, last_seen_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (_digest(token), expires, user_agent[:300], now_iso(), now_iso()),
        )
    return token


def _device_name(user_agent: str) -> str:
    """Edge and Opera also say Chrome, and Chrome also says Safari, so the order matters."""
    browsers = {"Edg": "Edge", "OPR": "Opera", "Firefox": "Firefox", "Chrome": "Chrome", "Safari": "Safari"}
    systems = {
        "Android": "Android", "iPhone": "iPhone", "iPad": "iPad", "Windows": "Windows", "Mac OS": "Mac",
        "Linux": "Linux",
    }  # fmt: skip
    browser = next((name for mark, name in browsers.items() if mark in user_agent), "Unknown browser")
    system = next((name for mark, name in systems.items() if mark in user_agent), None)
    return f"{browser} on {system}" if system else browser


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
