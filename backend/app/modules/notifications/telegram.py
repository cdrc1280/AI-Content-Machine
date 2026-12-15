"""Telegram Bot API. The token is part of every URL, so URLs and request errors are never shown or logged."""

import re
import secrets
from dataclasses import dataclass
from typing import Any

import httpx

from app.modules.connections.vault import Secret, delete_secret, get_secret, require_secret, save_secret
from app.modules.notifications.schemas import BotLink
from app.shared.errors import RuleViolation, StepFailed


class TelegramBusy(Exception):
    """Telegram could not be reached or asked to slow down. Trying again later can work."""


@dataclass(frozen=True)
class _Pending:
    token: str
    command: str


_pending: list[_Pending] = []


def is_connected() -> bool:
    return bool(get_secret(Secret.TELEGRAM_CHAT_ID))


def start_connect(token: str) -> BotLink:
    token = token.strip()
    if not re.fullmatch(r"\d+:[\w-]{30,}", token):
        raise RuleViolation("That is not a bot token. It looks like 123456789:AAE... and comes from @BotFather.")
    bot = _ask(token, "getMe")["username"]
    code = secrets.token_urlsafe(12)
    _pending[:] = [_Pending(token, f"/start {code}")]
    return BotLink(bot=bot, url=f"https://t.me/{bot}?start={code}", command=f"/start {code}")


def finish_connect() -> None:
    """Accepts only the chat that sent the one-time code. Anyone can find and message a bot."""
    if not _pending:
        raise RuleViolation("Paste the bot token again to start over")
    pending = _pending[0]
    for update in _ask(pending.token, "getUpdates", allowed_updates=["message"]):
        message = update.get("message", {})
        if message.get("text") == pending.command and message["chat"]["type"] == "private":
            chat_id = str(message["chat"]["id"])
            _ask(
                pending.token, "sendMessage", chat_id=chat_id, text="Connected. Studio notifications arrive here."
            )
            save_secret(Secret.TELEGRAM_BOT_TOKEN, pending.token)
            save_secret(Secret.TELEGRAM_CHAT_ID, chat_id)
            _pending.clear()
            return
    raise RuleViolation("No message from you yet. Open the bot, press Start, then check again.")


def disconnect() -> None:
    delete_secret(Secret.TELEGRAM_BOT_TOKEN)
    delete_secret(Secret.TELEGRAM_CHAT_ID)


def send(text: str) -> None:
    _call(
        require_secret(Secret.TELEGRAM_BOT_TOKEN),
        "sendMessage",
        chat_id=require_secret(Secret.TELEGRAM_CHAT_ID),
        text=text[:4000],
        link_preview_options={"is_disabled": True},
    )


def _ask(token: str, method: str, **body: object) -> Any:
    """For requests the owner is waiting on: being unreachable is an error to show now."""
    try:
        return _call(token, method, **body)
    except TelegramBusy as e:
        raise StepFailed(str(e)) from None


def _call(token: str, method: str, **body: object) -> Any:
    try:
        with httpx.Client(timeout=15) as http:
            reply = http.post(f"https://api.telegram.org/bot{token}/{method}", json=body)
    except httpx.HTTPError as e:
        raise TelegramBusy(f"Telegram could not be reached ({type(e).__name__})") from None
    if reply.status_code == 429 or reply.status_code >= 500:
        raise TelegramBusy(f"Telegram is busy ({reply.status_code}). Try again in a minute.")
    if reply.status_code in (401, 404):
        raise StepFailed("Telegram does not accept this bot token. Copy it again from @BotFather.")
    answer = reply.json()
    if not answer.get("ok"):
        raise StepFailed(f"Telegram: {answer.get('description', reply.status_code)}")
    return answer["result"]
