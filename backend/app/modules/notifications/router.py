from typing import Annotated

from fastapi import APIRouter, Query

from app.modules.notifications import store, telegram
from app.modules.notifications.schemas import BotLink, BotToken, Notices, Preferences, TelegramState
from app.shared.errors import StepFailed

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def read_notices(limit: Annotated[int, Query(ge=1, le=100)] = 30) -> Notices:
    return store.list_notices(limit)


@router.post("/read", status_code=204)
def mark_read(up_to: int) -> None:
    store.mark_read(up_to)


@router.delete("", status_code=204)
def clear_notices() -> None:
    store.clear_notices()


@router.get("/preferences")
def read_preferences() -> Preferences:
    return store.load_preferences()


@router.put("/preferences")
def update_preferences(body: Preferences) -> Preferences:
    store.save_preferences(body)
    return body


@router.get("/telegram")
def read_telegram() -> TelegramState:
    return store.telegram_state()


@router.post("/telegram/connect")
def connect_telegram(body: BotToken) -> BotLink:
    return telegram.start_connect(body.token)


@router.post("/telegram/finish", status_code=204)
def finish_telegram() -> None:
    telegram.finish_connect()


@router.post("/telegram/test", status_code=204)
def test_telegram() -> None:
    try:
        telegram.send("Test from your studio. Notifications work.")
    except telegram.TelegramBusy as e:
        raise StepFailed(str(e)) from None


@router.delete("/telegram", status_code=204)
def disconnect_telegram() -> None:
    telegram.disconnect()
