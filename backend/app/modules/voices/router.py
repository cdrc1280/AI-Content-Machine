from typing import Annotated

from fastapi import APIRouter, Body

from app.modules.voices import store
from app.modules.voices.schemas import FileKind, VoiceForm, Voices

router = APIRouter(prefix="/voices", tags=["voices"])


@router.get("")
def list_voices() -> Voices:
    return store.list_voices()


@router.post("", status_code=201)
def add_voice(body: VoiceForm) -> int:
    return store.add_voice(body)


@router.put("/{voice_id}/files/{kind}", status_code=204)
def save_file(
    voice_id: int, kind: FileKind, data: Annotated[bytes, Body(media_type="application/octet-stream")]
) -> None:
    store.save_file(voice_id, kind, data)


@router.post("/{voice_id}/clone", status_code=204)
def start_clone(voice_id: int) -> None:
    store.start_clone(voice_id)


@router.delete("/{voice_id}", status_code=204)
def delete_voice(voice_id: int) -> None:
    store.delete_voice(voice_id)
