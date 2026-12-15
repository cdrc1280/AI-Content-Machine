from typing import Annotated

from fastapi import APIRouter, Body, Response

from app.modules.profile import store
from app.modules.profile.schemas import Profile, ProfileForm

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("")
def read_profile() -> Profile:
    return store.load_profile()


@router.put("")
def update_profile(body: ProfileForm) -> Profile:
    store.save_profile(body)
    return store.load_profile()


@router.get("/photo", response_class=Response)
def read_photo() -> Response:
    image, media_type = store.get_photo()
    # The page adds ?v=<photo_version>, so a new photo has a new address.
    return Response(image, media_type=media_type, headers={"Cache-Control": "private, max-age=31536000"})


@router.put("/photo", status_code=204)
def update_photo(image: Annotated[bytes, Body(media_type="application/octet-stream")]) -> None:
    store.save_photo(image)


@router.delete("/photo", status_code=204)
def remove_photo() -> None:
    store.delete_photo()
