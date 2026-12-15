from fastapi import APIRouter

from app.modules.settings.schemas import AppSettings
from app.modules.settings.store import load_settings, save_settings

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
def read_settings() -> AppSettings:
    return load_settings()


@router.put("")
def update_settings(body: AppSettings) -> AppSettings:
    save_settings(body)
    return body
