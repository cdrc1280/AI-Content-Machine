"""What every provider call used and cost. The plan covers Claude, so its value is logged unbilled."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from enum import StrEnum

from app.shared.clock import now_iso
from app.shared.db import connect


@dataclass(frozen=True)
class Account:
    video_id: int | None = None
    series_id: int | None = None


_account: ContextVar[Account] = ContextVar("account", default=Account())  # noqa: B039


@contextmanager
def charge_to(account: Account) -> Iterator[None]:
    token = _account.set(account)
    try:
        yield
    finally:
        _account.reset(token)


class CallStatus(StrEnum):
    OK = "ok"
    REJECTED = "rejected"  # broke the schema or a rule
    TIMEOUT = "timeout"  # its tokens are unknown
    FAILED = "failed"


def log_call(
    purpose: str,
    model: str,
    tokens_in: int,
    tokens_out: int,
    tokens_cached: int,
    value_usd: float,
    status: CallStatus,
    provider: str = "claude",
) -> None:
    """One row per call to a model. `purpose` is the role, or what else the call was for."""
    account = _account.get()
    with connect() as conn:
        conn.execute(
            "INSERT INTO usage_log (video_id, series_id, provider, purpose, model, tokens_in, tokens_out,"
            " tokens_cached, status, cost_usd, billed, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)",
            (
                account.video_id, account.series_id, provider, purpose, model, tokens_in, tokens_out,
                tokens_cached, status, value_usd, now_iso(),
            ),
        )  # fmt: skip


def current_video() -> int | None:
    return _account.get().video_id


def spent(video_id: int) -> float:
    with connect() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(cost_usd), 0) FROM usage_log WHERE video_id = ?", (video_id,)
        ).fetchone()
    return float(row[0])
