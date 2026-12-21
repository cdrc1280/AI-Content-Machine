"""Telegram Bot API. The token is part of every URL, so URLs and request errors are never shown or logged."""

import re
import secrets
from typing import Any

import httpx

from app.modules.connections.keys import EnvKey, get_key, require_key
from app.modules.connections.vault import Secret, delete_secret, get_secret, require_secret, save_secret
from app.modules.notifications.schemas import BotLink
from app.shared.errors import RuleViolation, StepFailed


class TelegramBusy(Exception):
    """Telegram could not be reached or asked to slow down. Trying again later can work."""


_pending: list[str] = []


def is_connected() -> bool:
    return bool(get_key(EnvKey.TELEGRAM_BOT_TOKEN) and get_secret(Secret.TELEGRAM_CHAT_ID))


def start_connect() -> BotLink:
    token = require_key(EnvKey.TELEGRAM_BOT_TOKEN)
    if not re.fullmatch(r"\d+:[\w-]{30,}", token):
        raise RuleViolation(
            "TELEGRAM_BOT_TOKEN in .env is not a bot token."
            " It looks like 123456789:AAE... and comes from @BotFather."
        )
    bot = _ask(token, "getMe")["username"]
    code = secrets.token_urlsafe(12)
    _pending[:] = [f"/start {code}"]
    return BotLink(bot=bot, url=f"https://t.me/{bot}?start={code}", command=f"/start {code}")


def finish_connect() -> None:
    """Accepts only the chat that sent the one-time code. Anyone can find and message a bot."""
    if not _pending:
        raise RuleViolation("Press Next again to start over")
    command, token = _pending[0], require_key(EnvKey.TELEGRAM_BOT_TOKEN)
    for update in _ask(token, "getUpdates", allowed_updates=["message"]):
        message = update.get("message", {})
        if message.get("text") == command and message["chat"]["type"] == "private":
            chat_id = str(message["chat"]["id"])
            _ask(token, "sendMessage", chat_id=chat_id, text="Connected. Studio notifications arrive here.")
            save_secret(Secret.TELEGRAM_CHAT_ID, chat_id)
            _pending.clear()
            return
    raise RuleViolation("No message from you yet. Open the bot, press Start, then check again.")


def disconnect() -> None:
    delete_secret(Secret.TELEGRAM_CHAT_ID)


def send(text: str) -> None:
    _call(
        require_key(EnvKey.TELEGRAM_BOT_TOKEN),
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
        raise StepFailed(
            "Telegram does not accept this bot token. Copy it again from @BotFather into .env,"
            " then run: docker compose up -d"
        )
    answer = reply.json()
    if not answer.get("ok"):
        raise StepFailed(f"Telegram: {answer.get('description', reply.status_code)}")
    return answer["result"]
