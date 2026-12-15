from fastapi import APIRouter

from app.modules.licenses import store
from app.modules.licenses.schemas import LicenseForm, MusicFile

router = APIRouter(prefix="/music", tags=["music"])


@router.get("")
def list_music() -> list[MusicFile]:
    return store.list_music()


@router.put("/license", status_code=204)
def save_license(file: str, body: LicenseForm) -> None:
    store.save_music_license(file, body)
