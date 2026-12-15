import secrets
from typing import Literal

import httpx
from fastapi import APIRouter
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app.modules.connections.vault import Secret, delete_secret, require_secret, save_secret, saved_secrets
from app.modules.publishing import facebook, tiktok, youtube
from app.modules.publishing.dispatch import connected_platforms
from app.shared.errors import StepFailed

Service = Literal["pexels", "pixabay", "youtube", "facebook", "tiktok"]

router = APIRouter(prefix="/connections", tags=["connections"])
_pending_states: dict[str, str] = {}


class Connections(BaseModel):
    """Only says which secrets exist. Their values never leave the server."""

    saved: list[str]
    connected: list[str]
    youtube_redirect_uri: str


class SecretValue(BaseModel):
    value: str


class Message(BaseModel):
    message: str


class ConsentUrl(BaseModel):
    url: str


@router.get("")
def read_connections() -> Connections:
    return Connections(
        saved=sorted(saved_secrets()),
        connected=sorted(connected_platforms()),
        youtube_redirect_uri=youtube.redirect_uri(),
    )


@router.put("/secrets/{name}", status_code=204)
def put_secret(name: Secret, body: SecretValue) -> None:
    if body.value.strip():
        save_secret(name, body.value)
    else:
        delete_secret(name)


@router.post("/{service}/test")
def test_connection(service: Service) -> Message:
    match service:
        case "youtube":
            return Message(message=youtube.check())
        case "facebook":
            return Message(message=facebook.check())
        case "tiktok":
            return Message(message=tiktok.check())
        case "pexels":
            request = httpx.Request(
                "GET", "https://api.pexels.com/videos/search?query=ocean&per_page=1",
                headers={"Authorization": require_secret(Secret.PEXELS_API_KEY)},
            )  # fmt: skip
        case "pixabay":
            params: dict[str, str | int] = {
                "key": require_secret(Secret.PIXABAY_API_KEY),
                "q": "ocean",
                "per_page": 3,
            }
            request = httpx.Request("GET", "https://pixabay.com/api/videos/", params=params)
    try:
        with httpx.Client(timeout=15) as http:
            reply = http.send(request)
    except httpx.HTTPError as e:
        raise StepFailed(f"{service}: {type(e).__name__}") from e
    if reply.is_error:
        raise StepFailed(f"{service} answered {reply.status_code}. Check the key.")
    return Message(message="Key works")


@router.post("/youtube/connect")
def connect_youtube() -> ConsentUrl:
    return ConsentUrl(url=youtube.consent_url(_new_state("youtube")))


@router.get("/youtube/callback", include_in_schema=False)
def youtube_callback(state: str = "", code: str = "", error: str = "") -> RedirectResponse:
    if error or not code:
        return RedirectResponse("/connections?error=youtube")
    _use_state("youtube", state)
    youtube.finish_consent(code)
    return RedirectResponse("/connections?connected=youtube")


@router.post("/facebook/connect")
def connect_facebook(body: SecretValue) -> Message:
    return Message(message=facebook.connect_page(body.value.strip()))


@router.post("/tiktok/connect")
def connect_tiktok() -> ConsentUrl:
    return ConsentUrl(url=tiktok.consent_url(_new_state("tiktok")))


@router.post("/tiktok/finish")
def finish_tiktok(body: SecretValue) -> Message:
    code, state = tiktok.read_redirect(body.value)
    _use_state("tiktok", state)
    tiktok.finish_consent(code)
    return Message(message=tiktok.check())


def _new_state(platform: str) -> str:
    _pending_states[platform] = secrets.token_urlsafe(24)
    return _pending_states[platform]


def _use_state(platform: str, given: str) -> None:
    expected = _pending_states.pop(platform, "")
    if not expected or not secrets.compare_digest(expected, given):
        raise StepFailed("This sign-in link expired. Start connecting again.")
