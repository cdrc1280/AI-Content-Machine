from fastapi import APIRouter, Response

from app.modules.looks import store
from app.modules.looks.schemas import ArtStyle, ArtStyleForm, Avatar, AvatarForm, LookRequest

router = APIRouter(tags=["looks"])


@router.get("/art-styles")
def list_art_styles() -> list[ArtStyle]:
    return store.list_art_styles()


@router.post("/art-styles", status_code=201)
def add_art_style(body: ArtStyleForm) -> int:
    return store.add_art_style(body)


@router.put("/art-styles/{art_style_id}", status_code=204)
def change_art_style(art_style_id: int, body: ArtStyleForm) -> None:
    store.change_art_style(art_style_id, body)


@router.delete("/art-styles/{art_style_id}", status_code=204)
def delete_art_style(art_style_id: int) -> None:
    store.delete_art_style(art_style_id)


@router.post("/art-styles/{art_style_id}/preview", status_code=202)
def preview_art_style(art_style_id: int) -> None:
    store.preview_art_style(art_style_id)


@router.get("/avatars")
def list_avatars() -> list[Avatar]:
    return store.list_avatars()


@router.post("/avatars", status_code=201)
def add_avatar(body: AvatarForm) -> int:
    return store.add_avatar(body)


@router.put("/avatars/{avatar_id}", status_code=204)
def change_avatar(avatar_id: int, body: AvatarForm) -> None:
    store.change_avatar(avatar_id, body)


@router.delete("/avatars/{avatar_id}", status_code=204)
def delete_avatar(avatar_id: int) -> None:
    store.delete_avatar(avatar_id)


@router.post("/avatars/{avatar_id}/looks", status_code=202)
def draw_avatar(avatar_id: int, body: LookRequest) -> int:
    return store.draw_avatar(avatar_id, body.art_style_id)


@router.delete("/looks/{drawing_id}", status_code=204)
def delete_look(drawing_id: int) -> None:
    store.delete_look(drawing_id)


@router.get("/drawings/{drawing_id}.svg", response_class=Response)
def read_drawing(drawing_id: int) -> Response:
    return Response(store.drawing_svg(drawing_id), media_type="image/svg+xml")
