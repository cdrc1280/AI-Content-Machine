import json
from collections.abc import Callable
from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.modules.connections.keys import EnvKey
from app.modules.connections.vault import Secret, get_secret, save_secret
from app.modules.notifications import store, telegram
from app.modules.notifications.schemas import NoticeKind, Preferences
from app.shared.clock import now
from app.shared.db import connect, transaction
from app.shared.errors import RuleViolation

TOKEN = "123456:" + "A" * 35
REAL_CLIENT = httpx.Client
Handler = Callable[[str, dict[str, object]], httpx.Response]


def ok(result: object) -> httpx.Response:
    return httpx.Response(200, json={"ok": True, "result": result})


@pytest.fixture
def bot(monkeypatch: pytest.MonkeyPatch) -> Callable[[Handler], list[str]]:
    """Replaces Telegram. Returns the list of message texts it was asked to send."""

    def install(handler: Handler) -> list[str]:
        sent: list[str] = []

        def answer(request: httpx.Request) -> httpx.Response:
            method, body = request.url.path.rsplit("/", 1)[1], json.loads(request.content)
            if method == "sendMessage":
                sent.append(body["text"])
            return handler(method, body)

        transport = httpx.MockTransport(answer)
        monkeypatch.setattr(telegram.httpx, "Client", lambda **_: REAL_CLIENT(transport=transport))
        return sent

    return install


def add(kind: NoticeKind = NoticeKind.READY) -> None:
    with transaction() as conn:
        store.notify(conn, kind, "Title", "Body")


@pytest.fixture(autouse=True)
def bot_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(EnvKey.TELEGRAM_BOT_TOKEN, TOKEN)


def connect_chat() -> None:
    save_secret(Secret.TELEGRAM_CHAT_ID, "7")


def test_only_the_chat_with_the_one_time_code_is_connected(bot) -> None:
    updates: list[dict[str, object]] = []
    bot(lambda method, _: ok({"username": "my_bot"} if method == "getMe" else updates))
    link = telegram.start_connect()
    updates.append({"message": {"text": "/start", "chat": {"id": 666, "type": "private"}}})
    with pytest.raises(RuleViolation):
        telegram.finish_connect()
    assert get_secret(Secret.TELEGRAM_CHAT_ID) is None
    updates.append({"message": {"text": link.command, "chat": {"id": 7, "type": "private"}}})
    telegram.finish_connect()
    assert get_secret(Secret.TELEGRAM_CHAT_ID) == "7"


def test_each_place_gets_only_the_events_turned_on_for_it(bot) -> None:
    sent = bot(lambda *_: ok({}))
    connect_chat()
    store.save_preferences(Preferences(studio=[NoticeKind.READY], telegram=[NoticeKind.FAILED]))
    add(NoticeKind.READY)
    add(NoticeKind.FAILED)
    add(NoticeKind.LIVE)
    while store.deliver_next():
        pass
    assert [n.kind for n in store.list_notices(10).items] == [NoticeKind.READY]
    assert sent == ["Title\nBody"]


def test_a_notice_is_sent_once_and_waits_while_telegram_is_down(bot) -> None:
    connect_chat()
    add()
    bot(lambda *_: httpx.Response(503))
    with pytest.raises(telegram.TelegramBusy):
        store.deliver_next()
    sent = bot(lambda *_: ok({}))
    assert store.deliver_next()
    assert not store.deliver_next()
    assert len(sent) == 1


def test_old_notices_are_not_sent_after_a_long_time_offline(bot) -> None:
    sent = bot(lambda *_: ok({}))
    connect_chat()
    add()
    with connect() as conn:
        conn.execute("UPDATE notifications SET created_at = ?", ((now() - timedelta(hours=7)).isoformat(),))
    assert store.deliver_next()
    assert sent == []


def test_a_refused_message_is_reported_without_the_token(bot) -> None:
    bot(lambda *_: httpx.Response(403, json={"ok": False, "description": "bot was blocked by the user"}))
    connect_chat()
    add()
    store.deliver_next()
    assert store.telegram_state().last_error == "Telegram: bot was blocked by the user"


def test_telegram_is_off_while_its_token_is_not_in_env(monkeypatch: pytest.MonkeyPatch) -> None:
    connect_chat()
    monkeypatch.delenv(EnvKey.TELEGRAM_BOT_TOKEN)
    add()
    assert not store.telegram_state().connected
    assert not store.deliver_next()


def test_a_notice_that_arrives_while_reading_stays_unread(owner: TestClient) -> None:
    add()
    seen = owner.get("/api/notifications").json()["items"][0]["id"]
    add()
    assert owner.post(f"/api/notifications/read?up_to={seen}").status_code == 204
    assert owner.get("/api/notifications").json()["unread"] == 1
