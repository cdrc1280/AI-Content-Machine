"""YouTube Data API v3: OAuth, resumable upload, thumbnail and playlist."""

from urllib.parse import urlencode

import httpx

from app.modules.connections.keys import EnvKey, require_key
from app.modules.connections.vault import Secret, require_secret, save_secret
from app.modules.publishing.http import UPLOAD_TIMEOUT, call
from app.modules.publishing.schemas import Post, Published, PublishUncertain
from app.shared.config import get_config
from app.shared.db import connect
from app.shared.errors import StepFailed

API = "https://youtube.googleapis.com/youtube/v3"
UPLOAD = "https://youtube.googleapis.com/upload/youtube/v3"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube"
CATEGORY_EDUCATION = "27"
CHUNK = 8 * 1024 * 1024
RESUMES = 5


def redirect_uri() -> str:
    return f"{get_config().public_url}/api/connections/youtube/callback"


def consent_url(state: str) -> str:
    query = {
        "client_id": require_key(EnvKey.YOUTUBE_CLIENT_ID),
        "redirect_uri": redirect_uri(),
        "response_type": "code",
        "scope": SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(query)}"


def finish_consent(code: str) -> None:
    with httpx.Client(timeout=30) as http:
        tokens = _token(http, grant_type="authorization_code", code=code, redirect_uri=redirect_uri())
    if "refresh_token" not in tokens:
        raise StepFailed("Google sent no refresh token. Remove the app's access in your Google account and retry.")
    save_secret(Secret.YOUTUBE_REFRESH_TOKEN, tokens["refresh_token"])


def check() -> str:
    with httpx.Client(timeout=30) as http:
        reply = call(
            http,
            "YouTube",
            "GET",
            f"{API}/channels",
            params={"part": "snippet", "mine": "true"},
            headers=auth_header(http),
        )
    items = reply.json().get("items", [])
    if not items:
        raise StepFailed("This Google account has no YouTube channel")
    return f"Connected to {items[0]['snippet']['title']}"


def publish(post: Post, short: bool) -> Published:
    body = {
        "snippet": {
            "title": post.text.title,
            "description": post.text.body,
            "tags": post.text.tags,
            "categoryId": CATEGORY_EDUCATION,
        },
        "status": {
            "privacyStatus": post.privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
    }
    size = post.file.stat().st_size
    with httpx.Client(timeout=UPLOAD_TIMEOUT) as http:
        auth = auth_header(http)
        start = call(
            http, "YouTube upload", "POST", f"{UPLOAD}/videos",
            params={"uploadType": "resumable", "part": "snippet,status"}, json=body,
            headers={**auth, "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
        )  # fmt: skip
        video_id = _send(http, start.headers["location"], post, size)
        warning = _extras(http, auth, post, video_id, short)
    path = "shorts/" if short else "watch?v="
    return Published(video_id, f"https://www.youtube.com/{path}{video_id}", warning)


def _send(http: httpx.Client, session_url: str, post: Post, size: int) -> str:
    """Sends the file in chunks. After a dropped connection it asks YouTube where to resume."""
    offset, resumes = 0, 0
    all_sent = False
    with post.file.open("rb") as f:
        while True:
            try:
                if resumes and offset < 0:
                    reply = http.put(session_url, headers={"Content-Range": f"bytes */{size}"}, content=b"")
                else:
                    f.seek(offset)
                    chunk = f.read(CHUNK)
                    all_sent = all_sent or offset + len(chunk) >= size
                    span = f"bytes {offset}-{offset + len(chunk) - 1}/{size}"
                    reply = http.put(session_url, headers={"Content-Range": span}, content=chunk)
            except httpx.HTTPError as e:
                reply = None
                problem = type(e).__name__
            if reply is not None and reply.status_code in (200, 201):
                return str(reply.json()["id"])
            if reply is not None and reply.status_code == 308:
                received = reply.headers.get("range")
                offset = int(received.split("-")[1]) + 1 if received else 0
                continue
            if reply is not None and reply.status_code < 500:
                if all_sent and resumes:  # the dropped reply may have been the "done" one
                    raise PublishUncertain(f"YouTube upload: {reply.status_code} after the whole file was sent")
                raise StepFailed(f"YouTube upload: {reply.status_code} {reply.text[:200]}")
            if reply is not None:
                problem = f"server error {reply.status_code}"
            resumes += 1
            offset = -1
            if resumes > RESUMES:
                raise PublishUncertain(f"YouTube upload: {problem}")


def _extras(http: httpx.Client, auth: dict[str, str], post: Post, video_id: str, short: bool) -> str | None:
    """Thumbnail and playlist. The video is already live, so problems here are only warnings."""
    problems = []
    if not short:
        try:
            call(
                http, "Thumbnail", "POST", f"{UPLOAD}/thumbnails/set", params={"videoId": video_id},
                headers={**auth, "Content-Type": "image/jpeg"}, content=post.thumbnail.read_bytes(),
            )  # fmt: skip
        except StepFailed as e:
            problems.append(str(e))
    try:
        item = {
            "playlistId": _playlist(http, auth, post),
            "resourceId": {"kind": "youtube#video", "videoId": video_id},
        }
        call(
            http,
            "Playlist",
            "POST",
            f"{API}/playlistItems",
            params={"part": "snippet"},
            json={"snippet": item},
            headers=auth,
        )
    except StepFailed as e:
        problems.append(str(e))
    return "; ".join(problems) or None


def _playlist(http: httpx.Client, auth: dict[str, str], post: Post) -> str:
    with connect() as conn:
        row = conn.execute("SELECT playlist_id FROM playlists WHERE style_id = ?", (post.style.id,)).fetchone()
    if row:
        return str(row["playlist_id"])
    body = {
        "snippet": {"title": post.style.playlist_title, "description": post.style.playlist_description},
        "status": {"privacyStatus": post.privacy},
    }
    reply = call(
        http, "Playlist", "POST", f"{API}/playlists", params={"part": "snippet,status"}, json=body, headers=auth
    )
    with connect() as conn:
        conn.execute("INSERT INTO playlists VALUES (?, ?)", (post.style.id, reply.json()["id"]))
    return str(reply.json()["id"])


def auth_header(http: httpx.Client) -> dict[str, str]:
    tokens = _token(http, grant_type="refresh_token", refresh_token=require_secret(Secret.YOUTUBE_REFRESH_TOKEN))
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def _token(http: httpx.Client, **grant: str) -> dict[str, str]:
    client = {
        "client_id": require_key(EnvKey.YOUTUBE_CLIENT_ID),
        "client_secret": require_key(EnvKey.YOUTUBE_CLIENT_SECRET),
    }
    try:
        reply = call(http, "Google sign-in", "POST", TOKEN_URL, data={**client, **grant})
    except StepFailed as e:
        if "invalid_grant" in str(e) or "expired or revoked" in str(e):
            raise StepFailed("YouTube's sign-in expired. Reconnect YouTube on the Connections page.") from e
        raise
    tokens: dict[str, str] = reply.json()
    return tokens
